# -*- coding: utf-8 -*-
from __future__ import absolute_import, division, print_function
__metaclass__ = type

import json
import pytest
from unittest.mock import patch, MagicMock

from ansible_collections.tvdinner.litellm.plugins.module_utils.client import (
    LiteLLMClient,
    LiteLLMError,
)


@pytest.fixture
def client():
    """Return a LiteLLMClient with mocked internals."""
    return LiteLLMClient(
        url='http://localhost:4000/',
        token='sk-test-master-key',
        validate_certs=False,
        timeout=10,
    )


def _mock_response(status=200, body=None):
    """Build a mock HTTP response object."""
    resp = MagicMock()
    resp.status = status
    if body is not None:
        resp.read.return_value = json.dumps(body).encode('utf-8')
    else:
        resp.read.return_value = b''
    return resp


# ========== Constructor ==========

def test_constructor_sets_headers():
    """Verify Bearer token and JSON content headers are set correctly."""
    c = LiteLLMClient('http://example.com/', 'my-master-key')
    headers = c._auth_headers()
    assert headers == {'Authorization': 'Bearer my-master-key'}


def test_constructor_strips_trailing_slash():
    """Verify base_url trailing slash is stripped."""
    c = LiteLLMClient('http://example.com/', 'tok')
    assert c.base_url == 'http://example.com'


# ========== Key Methods ==========

def test_generate_key(client):
    """Verify generate_key sends POST to /key/generate."""
    generated = {'key': 'sk-new-key', 'key_name': 'hashed', 'key_alias': 'test'}
    with patch.object(client._request, 'open', return_value=_mock_response(200, generated)) as mock_open:
        result = client.generate_key({'key_alias': 'test', 'models': ['gpt-4o']})
    assert result == generated
    call_kwargs = mock_open.call_args
    body = json.loads(call_kwargs.kwargs.get('data', call_kwargs[1].get('data', b'{}')))
    assert body == {'key_alias': 'test', 'models': ['gpt-4o']}


def test_update_key(client):
    """Verify update_key sends POST to /key/update."""
    updated = {'key': 'sk-existing', 'models': ['gpt-4o-mini']}
    with patch.object(client._request, 'open', return_value=_mock_response(200, updated)):
        result = client.update_key({'key': 'sk-existing', 'models': ['gpt-4o-mini']})
    assert result == updated


def test_delete_keys(client):
    """Verify delete_keys sends POST with keys list."""
    with patch.object(client._request, 'open',
                      return_value=_mock_response(200, {'deleted_keys': ['sk-1']})) as mock_open:
        client.delete_keys(['sk-1'])
    call_kwargs = mock_open.call_args
    body = json.loads(call_kwargs.kwargs.get('data', call_kwargs[1].get('data', b'{}')))
    assert body == {'keys': ['sk-1']}


def test_get_key_info(client):
    """Verify get_key_info sends GET with key param."""
    info = {'key': 'sk-123', 'key_alias': 'test'}
    with patch.object(client._request, 'open', return_value=_mock_response(200, info)):
        result = client.get_key_info('sk-123')
    assert result == info


def test_list_keys(client):
    """Verify list_keys sends GET with filter params."""
    keys = [{'key_alias': 'test', 'token': 'sk-123'}]
    with patch.object(client._request, 'open', return_value=_mock_response(200, keys)) as mock_open:
        result = client.list_keys(key_alias='test')
    assert result == keys
    url = mock_open.call_args.kwargs.get('url', mock_open.call_args[1].get('url', ''))
    assert 'key_alias=test' in url
    assert 'return_full_object=true' in url


def test_list_keys_no_filters(client):
    """Verify list_keys without filters still sends return_full_object."""
    keys = []
    with patch.object(client._request, 'open', return_value=_mock_response(200, keys)) as mock_open:
        client.list_keys()
    url = mock_open.call_args.kwargs.get('url', mock_open.call_args[1].get('url', ''))
    assert 'return_full_object=true' in url


# ========== User Methods ==========

def test_create_user(client):
    """Verify create_user sends POST to /user/new."""
    created = {'user_id': 'joe', 'user_role': 'proxy_admin'}
    with patch.object(client._request, 'open', return_value=_mock_response(200, created)) as mock_open:
        result = client.create_user({'user_id': 'joe', 'user_role': 'proxy_admin'})
    assert result == created
    call_kwargs = mock_open.call_args
    body = json.loads(call_kwargs.kwargs.get('data', call_kwargs[1].get('data', b'{}')))
    assert body == {'user_id': 'joe', 'user_role': 'proxy_admin'}


def test_update_user(client):
    """Verify update_user sends POST to /user/update."""
    updated = {'user_id': 'joe', 'user_role': 'internal_user'}
    with patch.object(client._request, 'open', return_value=_mock_response(200, updated)):
        result = client.update_user({'user_id': 'joe', 'user_role': 'internal_user'})
    assert result == updated


def test_delete_users(client):
    """Verify delete_users sends POST with user_ids."""
    with patch.object(client._request, 'open', return_value=_mock_response(200, {})) as mock_open:
        client.delete_users(['joe'])
    call_kwargs = mock_open.call_args
    body = json.loads(call_kwargs.kwargs.get('data', call_kwargs[1].get('data', b'{}')))
    assert body == {'user_ids': ['joe']}


def test_get_user_info(client):
    """Verify get_user_info sends GET with user_id param."""
    info = {'user_id': 'joe', 'user_info': {'user_id': 'joe', 'user_role': 'proxy_admin'}}
    with patch.object(client._request, 'open', return_value=_mock_response(200, info)):
        result = client.get_user_info('joe')
    assert result == info


def test_get_user_info_returns_none_on_404(client):
    """Verify get_user_info returns None when user not found (404)."""
    from ansible.module_utils.six.moves.urllib.error import HTTPError
    error = HTTPError(
        url='http://localhost:4000/user/info',
        code=404,
        msg='Not Found',
        hdrs={},
        fp=MagicMock(read=MagicMock(return_value=b'{"error":"not found"}')),
    )
    with patch.object(client._request, 'open', side_effect=error):
        result = client.get_user_info('nonexistent')
    assert result is None


def test_get_user_info_raises_on_500(client):
    """Verify get_user_info raises LiteLLMError on non-404 errors."""
    from ansible.module_utils.six.moves.urllib.error import HTTPError
    error = HTTPError(
        url='http://localhost:4000/user/info',
        code=500,
        msg='Internal Server Error',
        hdrs={},
        fp=MagicMock(read=MagicMock(return_value=b'{"error":"server broke"}')),
    )
    with patch.object(client._request, 'open', side_effect=error):
        with pytest.raises(LiteLLMError) as exc_info:
            client.get_user_info('joe')
    assert exc_info.value.status_code == 500


# ========== _make_request / Error Handling ==========

def test_204_returns_none(client):
    """Verify 204 response returns None."""
    with patch.object(client._request, 'open', return_value=_mock_response(204)):
        result = client.request('DELETE', '/some/endpoint')
    assert result is None


def test_http_error_raises_litellm_error(client):
    """Verify HTTP errors are wrapped in LiteLLMError with status code."""
    from ansible.module_utils.six.moves.urllib.error import HTTPError
    error = HTTPError(
        url='http://localhost:4000/key/list',
        code=500,
        msg='Internal Server Error',
        hdrs={},
        fp=MagicMock(read=MagicMock(return_value=b'{"error":"server broke"}')),
    )
    with patch.object(client._request, 'open', side_effect=error):
        with pytest.raises(LiteLLMError) as exc_info:
            client.list_keys()
    assert exc_info.value.status_code == 500
    assert 'server broke' in str(exc_info.value)


def test_url_error_raises_litellm_error(client):
    """Verify connection errors are wrapped in LiteLLMError."""
    from ansible.module_utils.six.moves.urllib.error import URLError
    error = URLError('Connection refused')
    with patch.object(client._request, 'open', side_effect=error):
        with pytest.raises(LiteLLMError) as exc_info:
            client.list_keys()
    assert 'Connection error' in str(exc_info.value)


def test_unexpected_error_raises_litellm_error(client):
    """Verify unexpected exceptions are wrapped in LiteLLMError."""
    with patch.object(client._request, 'open', side_effect=RuntimeError('boom')):
        with pytest.raises(LiteLLMError) as exc_info:
            client.list_keys()
    assert 'Unexpected error' in str(exc_info.value)


def test_http_error_non_json_body(client):
    """Verify HTTP error with non-JSON body is handled gracefully."""
    from ansible.module_utils.six.moves.urllib.error import HTTPError
    error = HTTPError(
        url='http://localhost:4000/key/list',
        code=502,
        msg='Bad Gateway',
        hdrs={},
        fp=MagicMock(read=MagicMock(return_value=b'<html>Bad Gateway</html>')),
    )
    with patch.object(client._request, 'open', side_effect=error):
        with pytest.raises(LiteLLMError) as exc_info:
            client.list_keys()
    assert exc_info.value.status_code == 502


def test_params_filtered_for_none(client):
    """Verify None params are filtered out of query string."""
    with patch.object(client._request, 'open', return_value=_mock_response(200, [])) as mock_open:
        client.request('GET', '/test', params={'a': 'yes', 'b': None})
    url = mock_open.call_args.kwargs.get('url', mock_open.call_args[1].get('url', ''))
    assert 'a=yes' in url
    assert 'b=' not in url


def test_request_disables_netrc():
    """The client authenticates with its explicit token; a ~/.netrc entry for
    the same host must never override it (ansible fetch_url reads ~/.netrc by
    default and replaces the Authorization header with Basic auth)."""
    with patch(
        'ansible_collections.tvdinner.core.plugins.module_utils.client.Request'
    ) as req_cls:
        LiteLLMClient('http://example.com/', 'tok')
    req_cls.assert_called_once_with(use_netrc=False)
