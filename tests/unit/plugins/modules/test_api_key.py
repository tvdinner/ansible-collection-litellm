# -*- coding: utf-8 -*-
from __future__ import absolute_import, division, print_function
__metaclass__ = type

import pytest
from unittest.mock import patch, MagicMock

from ansible_collections.tvdinner.litellm.plugins.modules import api_key
from ansible_collections.tvdinner.litellm.plugins.module_utils.client import LiteLLMError

BASE_PARAMS = {
    'litellm_url': 'http://localhost:4000',
    'litellm_api_key': 'sk-master',
    'validate_certs': False,
    'timeout': 30,
    'key_alias': 'test-key',
    'state': 'present',
    'models': [],
    'max_budget': None,
    'duration': None,
    'user_id': None,
    'team_id': None,
    'metadata': None,
    'tpm_limit': None,
    'rpm_limit': None,
    'max_parallel_requests': None,
    'tags': None,
}


def _make_module(params, check_mode=False):
    m = MagicMock()
    m.params = {**BASE_PARAMS, **params}
    m.check_mode = check_mode
    m._diff = False
    results = {'exit': {}, 'fail': {}}
    m.exit_json.side_effect = lambda **kw: results['exit'].update(kw)

    def _fail(**kw):
        results['fail'].update(kw)
        raise SystemExit(1)

    m.fail_json.side_effect = _fail
    return m, results


# ========== Create ==========

@patch.object(api_key, '_cache_token')
@patch.object(api_key, '_load_token_cache', return_value={})
@patch.object(api_key, 'get_client_from_module')
@patch.object(api_key, 'AnsibleModule')
def test_create_key_when_absent(mock_am, mock_gcm, mock_ltc, mock_ct):
    """Creating a new key sets changed=True and returns token."""
    mod, res = _make_module({'key_alias': 'new-key', 'models': ['gpt-4o']})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.list_keys.return_value = []
    client.generate_key.return_value = {
        'key': 'sk-new-secret',
        'key_name': 'hashed-key',
        'models': ['gpt-4o'],
        'max_budget': None,
        'expires': None,
    }

    api_key.run_module()
    client.generate_key.assert_called_once()
    assert res['exit']['changed'] is True
    assert res['exit']['key']['token'] == 'sk-new-secret'
    mock_ct.assert_called_once_with('new-key', 'sk-new-secret')


# ========== Idempotent ==========

@patch.object(api_key, '_get_cached_token', return_value='sk-cached')
@patch.object(api_key, '_load_token_cache', return_value={'existing-key': 'sk-cached'})
@patch.object(api_key, 'get_client_from_module')
@patch.object(api_key, 'AnsibleModule')
def test_key_already_exists_no_change(mock_am, mock_gcm, mock_ltc, mock_gct):
    """Existing key with matching config sets changed=False."""
    mod, res = _make_module({'key_alias': 'existing-key', 'models': ['gpt-4o']})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    existing = {
        'key_alias': 'existing-key',
        'token': 'hashed-not-sk',
        'models': ['gpt-4o'],
        'max_budget': None,
        'tpm_limit': None,
        'rpm_limit': None,
        'max_parallel_requests': None,
        'tags': None,
        'metadata': None,
    }
    client.list_keys.return_value = [existing]

    api_key.run_module()
    client.generate_key.assert_not_called()
    client.update_key.assert_not_called()
    assert res['exit']['changed'] is False
    # Token should be restored from cache
    assert res['exit']['key']['token'] == 'sk-cached'


# ========== Update ==========

@patch.object(api_key, '_get_cached_token', return_value='sk-cached')
@patch.object(api_key, '_load_token_cache', return_value={'update-key': 'sk-cached'})
@patch.object(api_key, 'get_client_from_module')
@patch.object(api_key, 'AnsibleModule')
def test_update_key_when_models_differ(mock_am, mock_gcm, mock_ltc, mock_gct):
    """Key with different models sets changed=True and calls update_key."""
    mod, res = _make_module({'key_alias': 'update-key', 'models': ['gpt-4o', 'gpt-4o-mini']})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    existing = {
        'key_alias': 'update-key',
        'token': 'sk-old-token',
        'models': ['gpt-4o'],
        'max_budget': None,
        'tpm_limit': None,
        'rpm_limit': None,
        'max_parallel_requests': None,
        'tags': None,
        'metadata': None,
    }
    client.list_keys.return_value = [existing]
    updated = dict(existing, models=['gpt-4o', 'gpt-4o-mini'])
    client.list_keys.side_effect = [[existing], [updated]]

    api_key.run_module()
    client.update_key.assert_called_once()
    assert res['exit']['changed'] is True


@patch.object(api_key, '_get_cached_token', return_value=None)
@patch.object(api_key, '_load_token_cache', return_value={})
@patch.object(api_key, 'get_client_from_module')
@patch.object(api_key, 'AnsibleModule')
def test_update_key_max_budget(mock_am, mock_gcm, mock_ltc, mock_gct):
    """Key with different max_budget sets changed=True."""
    mod, res = _make_module({'key_alias': 'budget-key', 'max_budget': 200.0})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    existing = {
        'key_alias': 'budget-key',
        'token': 'sk-token',
        'models': [],
        'max_budget': 100.0,
        'tpm_limit': None,
        'rpm_limit': None,
        'max_parallel_requests': None,
        'tags': None,
        'metadata': None,
    }
    client.list_keys.return_value = [existing]
    client.list_keys.side_effect = [[existing], [dict(existing, max_budget=200.0)]]

    api_key.run_module()
    client.update_key.assert_called_once()
    assert res['exit']['changed'] is True


@patch.object(api_key, '_get_cached_token', return_value=None)
@patch.object(api_key, '_load_token_cache', return_value={})
@patch.object(api_key, 'get_client_from_module')
@patch.object(api_key, 'AnsibleModule')
def test_update_key_tags(mock_am, mock_gcm, mock_ltc, mock_gct):
    """Key with different tags sets changed=True."""
    mod, res = _make_module({'key_alias': 'tag-key', 'tags': ['new-tag']})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    existing = {
        'key_alias': 'tag-key',
        'token': 'sk-token',
        'models': [],
        'max_budget': None,
        'tpm_limit': None,
        'rpm_limit': None,
        'max_parallel_requests': None,
        'tags': ['old-tag'],
        'metadata': None,
    }
    client.list_keys.return_value = [existing]
    client.list_keys.side_effect = [[existing], [dict(existing, tags=['new-tag'])]]

    api_key.run_module()
    client.update_key.assert_called_once()
    assert res['exit']['changed'] is True


@patch.object(api_key, '_get_cached_token', return_value=None)
@patch.object(api_key, '_load_token_cache', return_value={})
@patch.object(api_key, 'get_client_from_module')
@patch.object(api_key, 'AnsibleModule')
def test_update_key_metadata(mock_am, mock_gcm, mock_ltc, mock_gct):
    """Key with different metadata sets changed=True."""
    mod, res = _make_module({'key_alias': 'meta-key', 'metadata': {'env': 'prod'}})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    existing = {
        'key_alias': 'meta-key',
        'token': 'sk-token',
        'models': [],
        'max_budget': None,
        'tpm_limit': None,
        'rpm_limit': None,
        'max_parallel_requests': None,
        'tags': None,
        'metadata': {'env': 'staging'},
    }
    client.list_keys.return_value = [existing]
    client.list_keys.side_effect = [[existing], [dict(existing, metadata={'env': 'prod'})]]

    api_key.run_module()
    client.update_key.assert_called_once()
    assert res['exit']['changed'] is True


# ========== Delete ==========

@patch.object(api_key, '_remove_cached_token')
@patch.object(api_key, '_load_token_cache', return_value={})
@patch.object(api_key, 'get_client_from_module')
@patch.object(api_key, 'AnsibleModule')
def test_delete_key_when_present(mock_am, mock_gcm, mock_ltc, mock_rct):
    """Deleting an existing key sets changed=True."""
    mod, res = _make_module({'key_alias': 'doomed', 'state': 'absent'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    existing = {'key_alias': 'doomed', 'token': 'sk-doomed'}
    client.list_keys.return_value = [existing]

    api_key.run_module()
    client.delete_keys.assert_called_once_with(['sk-doomed'])
    mock_rct.assert_called_once_with('doomed')
    assert res['exit']['changed'] is True


@patch.object(api_key, '_load_token_cache', return_value={})
@patch.object(api_key, 'get_client_from_module')
@patch.object(api_key, 'AnsibleModule')
def test_delete_key_when_absent(mock_am, mock_gcm, mock_ltc):
    """Deleting a non-existent key sets changed=False."""
    mod, res = _make_module({'key_alias': 'nope', 'state': 'absent'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.list_keys.return_value = []

    api_key.run_module()
    client.delete_keys.assert_not_called()
    assert res['exit']['changed'] is False


# ========== Check Mode ==========

@patch.object(api_key, '_load_token_cache', return_value={})
@patch.object(api_key, 'get_client_from_module')
@patch.object(api_key, 'AnsibleModule')
def test_check_mode_create(mock_am, mock_gcm, mock_ltc):
    """Check mode reports changed=True without calling generate_key."""
    mod, res = _make_module({'key_alias': 'new'}, check_mode=True)
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.list_keys.return_value = []

    api_key.run_module()
    client.generate_key.assert_not_called()
    assert res['exit']['changed'] is True


@patch.object(api_key, '_load_token_cache', return_value={})
@patch.object(api_key, 'get_client_from_module')
@patch.object(api_key, 'AnsibleModule')
def test_check_mode_delete(mock_am, mock_gcm, mock_ltc):
    """Check mode reports changed=True without calling delete_keys."""
    mod, res = _make_module({'key_alias': 'doomed', 'state': 'absent'}, check_mode=True)
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    existing = {'key_alias': 'doomed', 'token': 'sk-doomed'}
    client.list_keys.return_value = [existing]

    api_key.run_module()
    client.delete_keys.assert_not_called()
    assert res['exit']['changed'] is True


@patch.object(api_key, '_get_cached_token', return_value=None)
@patch.object(api_key, '_load_token_cache', return_value={})
@patch.object(api_key, 'get_client_from_module')
@patch.object(api_key, 'AnsibleModule')
def test_check_mode_update(mock_am, mock_gcm, mock_ltc, mock_gct):
    """Check mode reports changed=True without calling update_key."""
    mod, res = _make_module({'key_alias': 'upd', 'models': ['new-model']}, check_mode=True)
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    existing = {
        'key_alias': 'upd',
        'token': 'sk-token',
        'models': ['old-model'],
        'max_budget': None,
        'tpm_limit': None,
        'rpm_limit': None,
        'max_parallel_requests': None,
        'tags': None,
        'metadata': None,
    }
    client.list_keys.return_value = [existing]

    api_key.run_module()
    client.update_key.assert_not_called()
    assert res['exit']['changed'] is True


# ========== Error Handling ==========

@patch.object(api_key, '_cache_token')
@patch.object(api_key, '_load_token_cache', return_value={})
@patch.object(api_key, 'get_client_from_module')
@patch.object(api_key, 'AnsibleModule')
def test_api_error_calls_fail_json(mock_am, mock_gcm, mock_ltc, mock_ct):
    """API error results in fail_json."""
    mod, res = _make_module({'key_alias': 'err'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    # find_key_by_alias catches LiteLLMError from list_keys and returns None,
    # so raise the error on generate_key instead to hit the outer except.
    client.list_keys.return_value = []
    client.generate_key.side_effect = LiteLLMError('API error: boom', status_code=500)

    with pytest.raises(SystemExit):
        api_key.run_module()
    assert 'boom' in res['fail']['msg']


# ========== Token Cache ==========

@patch.object(api_key, '_get_cached_token', return_value='sk-real-token')
@patch.object(api_key, '_load_token_cache', return_value={'alias': 'sk-real-token'})
@patch.object(api_key, 'get_client_from_module')
@patch.object(api_key, 'AnsibleModule')
def test_cached_token_restored(mock_am, mock_gcm, mock_ltc, mock_gct):
    """When API returns hashed token, cached sk-... token is restored."""
    mod, res = _make_module({'key_alias': 'alias'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    existing = {
        'key_alias': 'alias',
        'token': 'hashed-not-sk-prefix',
        'models': [],
        'max_budget': None,
        'tpm_limit': None,
        'rpm_limit': None,
        'max_parallel_requests': None,
        'tags': None,
        'metadata': None,
    }
    client.list_keys.return_value = [existing]

    api_key.run_module()
    assert res['exit']['key']['token'] == 'sk-real-token'


# ========== find_key_by_alias edge cases ==========

@patch.object(api_key, '_load_token_cache', return_value={})
@patch.object(api_key, 'get_client_from_module')
@patch.object(api_key, 'AnsibleModule')
def test_find_key_dict_response(mock_am, mock_gcm, mock_ltc):
    """find_key_by_alias handles dict response with 'keys' field."""
    mod, res = _make_module({'key_alias': 'dict-key'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    # Return dict format {'keys': [...]}
    client.list_keys.return_value = {'keys': [{
        'key_alias': 'dict-key',
        'token': 'sk-dict',
        'models': [],
        'max_budget': None,
        'tpm_limit': None,
        'rpm_limit': None,
        'max_parallel_requests': None,
        'tags': None,
        'metadata': None,
    }]}

    api_key.run_module()
    assert res['exit']['changed'] is False
    assert res['exit']['key']['key_alias'] == 'dict-key'


@patch.object(api_key, '_cache_token')
@patch.object(api_key, '_load_token_cache', return_value={})
@patch.object(api_key, 'get_client_from_module')
@patch.object(api_key, 'AnsibleModule')
def test_find_key_list_keys_error_creates_new(mock_am, mock_gcm, mock_ltc, mock_ct):
    """When list_keys raises, find_key_by_alias returns None, so key is created."""
    mod, res = _make_module({'key_alias': 'new-after-err'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.list_keys.side_effect = [
        LiteLLMError('API error', status_code=500),  # find_key_by_alias
    ]
    client.generate_key.return_value = {
        'key': 'sk-generated',
        'key_name': 'hashed',
        'models': [],
        'max_budget': None,
        'expires': None,
    }

    api_key.run_module()
    assert res['exit']['changed'] is True
    assert res['exit']['key']['token'] == 'sk-generated'
