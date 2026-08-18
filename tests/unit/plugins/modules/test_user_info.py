# -*- coding: utf-8 -*-
from __future__ import absolute_import, division, print_function
__metaclass__ = type

import pytest
from unittest.mock import patch, MagicMock

from ansible_collections.tvdinner.litellm.plugins.modules import user_info
from ansible_collections.tvdinner.litellm.plugins.module_utils.client import LiteLLMError

BASE_PARAMS = {
    'litellm_url': 'http://localhost:4000',
    'litellm_api_key': 'sk-master',
    'validate_certs': False,
    'timeout': 30,
    'user_id': 'test-user',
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


# ========== User Found ==========

@patch.object(user_info, 'get_client_from_module')
@patch.object(user_info, 'AnsibleModule')
def test_user_found_nested(mock_am, mock_gcm):
    """User found with nested user_info returns correct data."""
    mod, res = _make_module({'user_id': 'joe'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = {
        'user_info': {
            'user_id': 'joe',
            'user_email': 'joe@example.com',
            'user_role': 'proxy_admin',
        }
    }

    user_info.run_module()
    assert res['exit']['exists'] is True
    assert res['exit']['user']['user_id'] == 'joe'
    assert res['exit']['changed'] is False


@patch.object(user_info, 'get_client_from_module')
@patch.object(user_info, 'AnsibleModule')
def test_user_found_flat(mock_am, mock_gcm):
    """User found with flat dict (no user_info nesting)."""
    mod, res = _make_module({'user_id': 'flat-joe'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = {
        'user_id': 'flat-joe',
        'user_role': 'internal_user',
    }

    user_info.run_module()
    assert res['exit']['exists'] is True
    assert res['exit']['user']['user_id'] == 'flat-joe'


# ========== User Not Found ==========

@patch.object(user_info, 'get_client_from_module')
@patch.object(user_info, 'AnsibleModule')
def test_user_not_found(mock_am, mock_gcm):
    """Non-existent user returns exists=False."""
    mod, res = _make_module({'user_id': 'ghost'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = None

    user_info.run_module()
    assert res['exit']['exists'] is False
    assert 'user' not in res['exit']


@patch.object(user_info, 'get_client_from_module')
@patch.object(user_info, 'AnsibleModule')
def test_user_not_found_404_exception(mock_am, mock_gcm):
    """404 LiteLLMError returns exists=False instead of failing."""
    mod, res = _make_module({'user_id': 'missing'})
    # exit_json must raise to stop execution in the 404 handler,
    # otherwise the code falls through to fail_json on line 87.

    def _exit(**kw):
        res['exit'].update(kw)
        raise SystemExit(0)
    mod.exit_json.side_effect = _exit
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.side_effect = LiteLLMError('Not found', status_code=404)

    with pytest.raises(SystemExit):
        user_info.run_module()
    assert res['exit']['exists'] is False


# ========== Check Mode ==========

@patch.object(user_info, 'get_client_from_module')
@patch.object(user_info, 'AnsibleModule')
def test_check_mode_still_queries(mock_am, mock_gcm):
    """Check mode still queries the API (read-only module)."""
    mod, res = _make_module({'user_id': 'joe'}, check_mode=True)
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.return_value = {
        'user_info': {'user_id': 'joe', 'user_role': 'proxy_admin'}
    }

    user_info.run_module()
    client.get_user_info.assert_called_once_with('joe')
    assert res['exit']['changed'] is False
    assert res['exit']['exists'] is True


# ========== Error Handling ==========

@patch.object(user_info, 'get_client_from_module')
@patch.object(user_info, 'AnsibleModule')
def test_api_error_calls_fail_json(mock_am, mock_gcm):
    """Non-404 API error results in fail_json."""
    mod, res = _make_module({'user_id': 'err'})
    mock_am.return_value = mod
    client = MagicMock()
    mock_gcm.return_value = client
    client.get_user_info.side_effect = LiteLLMError('Server error', status_code=500)

    with pytest.raises(SystemExit):
        user_info.run_module()
    assert 'Server error' in res['fail']['msg']
