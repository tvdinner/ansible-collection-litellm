# -*- coding: utf-8 -*-
from __future__ import absolute_import, division, print_function
__metaclass__ = type

import pytest
from unittest.mock import patch, MagicMock

from ansible_collections.tvdinner.litellm.plugins.modules import user
from ansible_collections.tvdinner.litellm.plugins.module_utils.client import LiteLLMError

BASE_PARAMS = {
    'litellm_url': 'http://localhost:4000',
    'litellm_api_key': 'sk-master',
    'validate_certs': False,
    'timeout': 30,
    'user_id': 'test-user',
    'state': 'present',
    'user_email': None,
    'user_role': None,
    'user_alias': None,
    'max_budget': None,
    'models': None,
    'auto_create_key': True,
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

@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_create_user_when_absent(mock_am, mock_gcm):
    """Creating a new user sets changed=True."""
    mod, res = _make_module({
        'user_id': 'new-user',
        'user_email': 'new@example.com',
        'user_role': 'internal_user',
    })
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = None
    client.create_user.return_value = {
        'user_id': 'new-user',
        'user_email': 'new@example.com',
        'user_role': 'internal_user',
    }

    user.run_module()
    client.create_user.assert_called_once()
    call_data = client.create_user.call_args[0][0]
    assert call_data['user_id'] == 'new-user'
    assert call_data['auto_create_key'] is True
    assert res['exit']['changed'] is True
    assert res['exit']['user']['user_id'] == 'new-user'


@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_create_user_no_auto_key(mock_am, mock_gcm):
    """Creating user with auto_create_key=False passes it in payload."""
    mod, res = _make_module({'user_id': 'no-key-user', 'auto_create_key': False})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = None
    client.create_user.return_value = {'user_id': 'no-key-user'}

    user.run_module()
    call_data = client.create_user.call_args[0][0]
    assert call_data['auto_create_key'] is False


# ========== Idempotent ==========

@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_user_already_exists_no_change(mock_am, mock_gcm):
    """Existing user with matching config sets changed=False."""
    mod, res = _make_module({
        'user_id': 'existing-user',
        'user_email': 'joe@example.com',
        'user_role': 'proxy_admin',
    })
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = {
        'user_info': {
            'user_id': 'existing-user',
            'user_email': 'joe@example.com',
            'user_role': 'proxy_admin',
            'user_alias': None,
            'max_budget': None,
            'models': None,
        }
    }

    user.run_module()
    client.create_user.assert_not_called()
    client.update_user.assert_not_called()
    assert res['exit']['changed'] is False
    assert res['exit']['user']['user_id'] == 'existing-user'


@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_user_exists_flat_dict(mock_am, mock_gcm):
    """Existing user returned as flat dict (no user_info nesting)."""
    mod, res = _make_module({'user_id': 'flat-user', 'user_role': 'internal_user'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = {
        'user_id': 'flat-user',
        'user_role': 'internal_user',
        'user_email': None,
        'user_alias': None,
        'max_budget': None,
        'models': None,
    }

    user.run_module()
    assert res['exit']['changed'] is False


# ========== Update ==========

@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_update_user_email(mock_am, mock_gcm):
    """User with different email sets changed=True."""
    mod, res = _make_module({
        'user_id': 'upd-user',
        'user_email': 'new@example.com',
    })
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = {
        'user_info': {
            'user_id': 'upd-user',
            'user_email': 'old@example.com',
            'user_role': None,
            'user_alias': None,
            'max_budget': None,
            'models': None,
        }
    }
    client.update_user.return_value = {
        'user_id': 'upd-user',
        'user_email': 'new@example.com',
    }

    user.run_module()
    client.update_user.assert_called_once()
    call_data = client.update_user.call_args[0][0]
    assert call_data['user_email'] == 'new@example.com'
    assert 'auto_create_key' not in call_data  # for_update=True
    assert res['exit']['changed'] is True


@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_update_user_role(mock_am, mock_gcm):
    """User with different role sets changed=True."""
    mod, res = _make_module({'user_id': 'role-user', 'user_role': 'proxy_admin'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = {
        'user_info': {
            'user_id': 'role-user',
            'user_role': 'internal_user',
            'user_email': None,
            'user_alias': None,
            'max_budget': None,
            'models': None,
        }
    }
    client.update_user.return_value = {'user_id': 'role-user', 'user_role': 'proxy_admin'}

    user.run_module()
    assert res['exit']['changed'] is True


@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_update_user_models(mock_am, mock_gcm):
    """User with different models sets changed=True."""
    mod, res = _make_module({'user_id': 'mod-user', 'models': ['gpt-4o', 'claude-3']})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = {
        'user_info': {
            'user_id': 'mod-user',
            'user_role': None,
            'user_email': None,
            'user_alias': None,
            'max_budget': None,
            'models': ['gpt-4o'],
        }
    }
    client.update_user.return_value = {'user_id': 'mod-user', 'models': ['gpt-4o', 'claude-3']}

    user.run_module()
    assert res['exit']['changed'] is True


@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_update_user_max_budget(mock_am, mock_gcm):
    """User with different max_budget sets changed=True."""
    mod, res = _make_module({'user_id': 'budget-user', 'max_budget': 500.0})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = {
        'user_info': {
            'user_id': 'budget-user',
            'user_role': None,
            'user_email': None,
            'user_alias': None,
            'max_budget': 100.0,
            'models': None,
        }
    }
    client.update_user.return_value = {'user_id': 'budget-user', 'max_budget': 500.0}

    user.run_module()
    assert res['exit']['changed'] is True


@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_update_user_alias(mock_am, mock_gcm):
    """User with different user_alias sets changed=True."""
    mod, res = _make_module({'user_id': 'alias-user', 'user_alias': 'New Name'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = {
        'user_info': {
            'user_id': 'alias-user',
            'user_role': None,
            'user_email': None,
            'user_alias': 'Old Name',
            'max_budget': None,
            'models': None,
        }
    }
    client.update_user.return_value = {'user_id': 'alias-user', 'user_alias': 'New Name'}

    user.run_module()
    assert res['exit']['changed'] is True


# ========== Delete ==========

@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_delete_user_when_present(mock_am, mock_gcm):
    """Deleting an existing user sets changed=True."""
    mod, res = _make_module({'user_id': 'doomed', 'state': 'absent'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = {'user_info': {'user_id': 'doomed'}}

    user.run_module()
    client.delete_users.assert_called_once_with(['doomed'])
    assert res['exit']['changed'] is True


@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_delete_user_when_absent(mock_am, mock_gcm):
    """Deleting a non-existent user sets changed=False."""
    mod, res = _make_module({'user_id': 'nope', 'state': 'absent'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = None

    user.run_module()
    client.delete_users.assert_not_called()
    assert res['exit']['changed'] is False


# ========== Check Mode ==========

@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_check_mode_create(mock_am, mock_gcm):
    """Check mode reports changed=True without calling create_user."""
    mod, res = _make_module({'user_id': 'new'}, check_mode=True)
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = None

    user.run_module()
    client.create_user.assert_not_called()
    assert res['exit']['changed'] is True


@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_check_mode_delete(mock_am, mock_gcm):
    """Check mode reports changed=True without calling delete_users."""
    mod, res = _make_module({'user_id': 'doomed', 'state': 'absent'}, check_mode=True)
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = {'user_info': {'user_id': 'doomed'}}

    user.run_module()
    client.delete_users.assert_not_called()
    assert res['exit']['changed'] is True


@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_check_mode_update(mock_am, mock_gcm):
    """Check mode reports changed=True without calling update_user."""
    mod, res = _make_module({'user_id': 'upd', 'user_email': 'new@e.com'}, check_mode=True)
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = {
        'user_info': {
            'user_id': 'upd',
            'user_email': 'old@e.com',
            'user_role': None,
            'user_alias': None,
            'max_budget': None,
            'models': None,
        }
    }

    user.run_module()
    client.update_user.assert_not_called()
    assert res['exit']['changed'] is True
    assert res['exit']['user']['user_email'] == 'old@e.com'


# ========== 409 Conflict Handling ==========

@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_409_conflict_falls_back_to_update(mock_am, mock_gcm):
    """409 on create falls back to update_user."""
    mod, res = _make_module({
        'user_id': 'conflict-user',
        'user_role': 'internal_user',
    })
    # exit_json must raise to stop execution in the 409 handler,
    # otherwise the code falls through to fail_json on line 243.

    def _exit(**kw):
        res['exit'].update(kw)
        raise SystemExit(0)
    mod.exit_json.side_effect = _exit
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = None
    client.create_user.side_effect = LiteLLMError('User already exists', status_code=409)
    client.update_user.return_value = {'user_id': 'conflict-user', 'user_role': 'internal_user'}

    with pytest.raises(SystemExit):
        user.run_module()
    client.update_user.assert_called_once()
    assert res['exit']['changed'] is True
    assert res['exit']['user']['user_id'] == 'conflict-user'


@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_409_conflict_update_also_fails(mock_am, mock_gcm):
    """409 on create + failed update calls fail_json."""
    mod, res = _make_module({'user_id': 'double-fail'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = None
    client.create_user.side_effect = LiteLLMError('User already exists', status_code=409)
    client.update_user.side_effect = LiteLLMError('Update failed', status_code=500)

    with pytest.raises(SystemExit):
        user.run_module()
    assert 'Update failed' in res['fail']['msg']


# ========== Error Handling ==========

@patch.object(user, 'get_client_from_module')
@patch.object(user, 'AnsibleModule')
def test_api_error_calls_fail_json(mock_am, mock_gcm):
    """Non-409 API error results in fail_json."""
    mod, res = _make_module({'user_id': 'err'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.side_effect = LiteLLMError('API error: boom', status_code=500)

    with pytest.raises(SystemExit):
        user.run_module()
    assert 'boom' in res['fail']['msg']
