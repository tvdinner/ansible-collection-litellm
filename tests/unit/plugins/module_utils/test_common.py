# -*- coding: utf-8 -*-
from __future__ import absolute_import, division, print_function
__metaclass__ = type

from unittest.mock import MagicMock

from ansible_collections.tvdinner.litellm.plugins.module_utils.common import (
    litellm_argument_spec,
    get_client_from_module,
    normalize_key,
    normalize_user,
    lists_equal,
)


# ========== litellm_argument_spec ==========

def test_argument_spec_has_required_keys():
    """Verify argument spec includes all connection params."""
    spec = litellm_argument_spec()
    assert 'litellm_url' in spec
    assert 'litellm_api_key' in spec
    assert 'validate_certs' in spec
    assert 'timeout' in spec


def test_argument_spec_url_required():
    """Verify litellm_url is required."""
    spec = litellm_argument_spec()
    assert spec['litellm_url']['required'] is True


def test_argument_spec_api_key_no_log():
    """Verify litellm_api_key has no_log=True."""
    spec = litellm_argument_spec()
    assert spec['litellm_api_key']['no_log'] is True


def test_argument_spec_defaults():
    """Verify default values for optional params."""
    spec = litellm_argument_spec()
    assert spec['validate_certs']['default'] is True
    assert spec['timeout']['default'] == 30


# ========== get_client_from_module ==========

def test_get_client_from_module():
    """Verify get_client_from_module returns a LiteLLMClient."""
    module = MagicMock()
    module.params = {
        'litellm_url': 'http://localhost:4000',
        'litellm_api_key': 'sk-master',
        'validate_certs': False,
        'timeout': 15,
    }
    client = get_client_from_module(module)
    assert client.base_url == 'http://localhost:4000'
    assert client.token == 'sk-master'
    assert client.validate_certs is False
    assert client.timeout == 15


# ========== normalize_key ==========

def test_normalize_key_basic():
    """Verify normalize_key extracts expected fields."""
    key = {
        'key_alias': 'test-key',
        'models': ['gpt-4o', 'gpt-3.5-turbo'],
        'max_budget': 100.0,
        'tpm_limit': 1000,
        'rpm_limit': 60,
        'max_parallel_requests': 10,
        'duration': '30d',
        'user_id': 'joe',
        'team_id': 'team1',
        'tags': ['prod', 'api'],
        'extra_field': 'ignored',
    }
    result = normalize_key(key)
    assert result['key_alias'] == 'test-key'
    assert result['models'] == ['gpt-3.5-turbo', 'gpt-4o']  # sorted
    assert result['tags'] == ['api', 'prod']  # sorted
    assert result['max_budget'] == 100.0
    assert 'extra_field' not in result


def test_normalize_key_none():
    """Verify normalize_key returns None for None input."""
    assert normalize_key(None) is None


def test_normalize_key_empty_lists():
    """Verify normalize_key handles None/empty models and tags."""
    key = {'key_alias': 'empty'}
    result = normalize_key(key)
    assert result['models'] == []
    assert result['tags'] == []


def test_normalize_key_sorts_models():
    """Verify models list is sorted."""
    key = {'models': ['z-model', 'a-model', 'm-model']}
    result = normalize_key(key)
    assert result['models'] == ['a-model', 'm-model', 'z-model']


# ========== normalize_user ==========

def test_normalize_user_basic():
    """Verify normalize_user extracts expected fields."""
    user = {
        'user_id': 'joe',
        'user_email': 'joe@example.com',
        'user_role': 'proxy_admin',
        'user_alias': 'Joe',
        'max_budget': 500.0,
        'models': ['gpt-4o', 'claude-3'],
        'extra_field': 'ignored',
    }
    result = normalize_user(user)
    assert result['user_id'] == 'joe'
    assert result['user_email'] == 'joe@example.com'
    assert result['models'] == ['claude-3', 'gpt-4o']  # sorted
    assert 'extra_field' not in result


def test_normalize_user_none():
    """Verify normalize_user returns None for None input."""
    assert normalize_user(None) is None


def test_normalize_user_empty_models():
    """Verify normalize_user handles None/empty models."""
    user = {'user_id': 'joe'}
    result = normalize_user(user)
    assert result['models'] == []


# ========== lists_equal ==========

def test_lists_equal_same_order():
    """Verify equal lists in same order return True."""
    assert lists_equal(['a', 'b', 'c'], ['a', 'b', 'c']) is True


def test_lists_equal_different_order():
    """Verify equal lists in different order return True."""
    assert lists_equal(['c', 'a', 'b'], ['a', 'b', 'c']) is True


def test_lists_equal_different_content():
    """Verify different lists return False."""
    assert lists_equal(['a', 'b'], ['a', 'c']) is False


def test_lists_equal_different_lengths():
    """Verify lists of different lengths return False."""
    assert lists_equal(['a', 'b'], ['a', 'b', 'c']) is False


def test_lists_equal_none_vs_empty():
    """Verify None and empty list are treated as equal."""
    assert lists_equal(None, []) is True
    assert lists_equal([], None) is True
    assert lists_equal(None, None) is True


def test_lists_equal_none_vs_nonempty():
    """Verify None and non-empty list are not equal."""
    assert lists_equal(None, ['a']) is False
