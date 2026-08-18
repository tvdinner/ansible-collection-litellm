# -*- coding: utf-8 -*-
from __future__ import absolute_import, division, print_function
__metaclass__ = type

import pytest
from unittest.mock import patch, MagicMock

from ansible_collections.tvdinner.litellm.plugins.modules import api_key_info
from ansible_collections.tvdinner.litellm.plugins.module_utils.client import LiteLLMError

BASE_PARAMS = {
    'litellm_url': 'http://localhost:4000',
    'litellm_api_key': 'sk-master',
    'validate_certs': False,
    'timeout': 30,
    'key': None,
    'key_alias': None,
    'user_id': None,
    'team_id': None,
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


# ========== Lookup by key ==========

@patch.object(api_key_info, 'get_client_from_module')
@patch.object(api_key_info, 'AnsibleModule')
def test_lookup_by_key(mock_am, mock_gcm):
    """Looking up by key string returns key info."""
    mod, res = _make_module({'key': 'sk-test-123'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_key_info.return_value = {'key': 'sk-test-123', 'key_alias': 'test'}

    api_key_info.run_module()
    client.get_key_info.assert_called_once_with('sk-test-123')
    assert res['exit']['key']['key_alias'] == 'test'
    assert res['exit']['changed'] is False


# ========== Lookup by alias ==========

@patch.object(api_key_info, 'get_client_from_module')
@patch.object(api_key_info, 'AnsibleModule')
def test_lookup_by_alias_list(mock_am, mock_gcm):
    """Looking up by alias returns keys list (list response)."""
    mod, res = _make_module({'key_alias': 'test-alias'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.list_keys.return_value = [{'key_alias': 'test-alias', 'token': 'sk-1'}]

    api_key_info.run_module()
    assert len(res['exit']['keys']) == 1
    assert res['exit']['changed'] is False


@patch.object(api_key_info, 'get_client_from_module')
@patch.object(api_key_info, 'AnsibleModule')
def test_lookup_by_alias_dict(mock_am, mock_gcm):
    """Looking up by alias returns keys list (dict response)."""
    mod, res = _make_module({'key_alias': 'test-alias'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.list_keys.return_value = {'keys': [{'key_alias': 'test-alias'}]}

    api_key_info.run_module()
    assert len(res['exit']['keys']) == 1


# ========== Lookup by user_id ==========

@patch.object(api_key_info, 'get_client_from_module')
@patch.object(api_key_info, 'AnsibleModule')
def test_lookup_by_user_id(mock_am, mock_gcm):
    """Looking up by user_id returns filtered keys."""
    mod, res = _make_module({'user_id': 'joe'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.list_keys.return_value = [{'key_alias': 'joe-key', 'user_id': 'joe'}]

    api_key_info.run_module()
    client.list_keys.assert_called_once_with(key_alias=None, user_id='joe', team_id=None)
    assert len(res['exit']['keys']) == 1


# ========== Lookup by team_id ==========

@patch.object(api_key_info, 'get_client_from_module')
@patch.object(api_key_info, 'AnsibleModule')
def test_lookup_by_team_id(mock_am, mock_gcm):
    """Looking up by team_id returns filtered keys."""
    mod, res = _make_module({'team_id': 'team1'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.list_keys.return_value = []

    api_key_info.run_module()
    client.list_keys.assert_called_once_with(key_alias=None, user_id=None, team_id='team1')
    assert res['exit']['keys'] == []


# ========== Empty results ==========

@patch.object(api_key_info, 'get_client_from_module')
@patch.object(api_key_info, 'AnsibleModule')
def test_empty_list_response(mock_am, mock_gcm):
    """Empty list response returns empty keys list."""
    mod, res = _make_module({'key_alias': 'nonexistent'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.list_keys.return_value = []

    api_key_info.run_module()
    assert res['exit']['keys'] == []


@patch.object(api_key_info, 'get_client_from_module')
@patch.object(api_key_info, 'AnsibleModule')
def test_non_list_non_dict_response(mock_am, mock_gcm):
    """Unexpected response type returns empty keys list."""
    mod, res = _make_module({'key_alias': 'weird'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.list_keys.return_value = "unexpected"

    api_key_info.run_module()
    assert res['exit']['keys'] == []


# ========== Error Handling ==========

@patch.object(api_key_info, 'get_client_from_module')
@patch.object(api_key_info, 'AnsibleModule')
def test_api_error_calls_fail_json(mock_am, mock_gcm):
    """API error results in fail_json."""
    mod, res = _make_module({'key': 'sk-bad'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_key_info.side_effect = LiteLLMError('API error: not found', status_code=404)

    with pytest.raises(SystemExit):
        api_key_info.run_module()
    assert 'not found' in res['fail']['msg']


# ========== Check Mode ==========

@patch.object(api_key_info, 'get_client_from_module')
@patch.object(api_key_info, 'AnsibleModule')
def test_check_mode_still_queries(mock_am, mock_gcm):
    """Check mode still queries the API (read-only module)."""
    mod, res = _make_module({'key_alias': 'test'}, check_mode=True)
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.list_keys.return_value = [{'key_alias': 'test'}]

    api_key_info.run_module()
    client.list_keys.assert_called_once()
    assert res['exit']['changed'] is False
