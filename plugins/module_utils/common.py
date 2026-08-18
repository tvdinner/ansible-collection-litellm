# -*- coding: utf-8 -*-
# Copyright: (c) 2024-2026, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

from ansible_collections.tvdinner.core.plugins.module_utils.client import TVDinnerError as LiteLLMError  # noqa: F401
from ansible_collections.tvdinner.core.plugins.module_utils.common import (
    client_from_module,
    connection_argument_spec,
)
from ansible_collections.tvdinner.litellm.plugins.module_utils.client import LiteLLMClient


def litellm_argument_spec():
    """Return the common connection argument spec for litellm modules."""
    return connection_argument_spec('litellm_url', 'litellm_api_key')


def get_client_from_module(module):
    """Create a LiteLLMClient from module params."""
    return client_from_module(module, LiteLLMClient, 'litellm_url', 'litellm_api_key')


def normalize_key(key):
    """Normalize API key data for comparison."""
    if key is None:
        return None

    return {
        'key_alias': key.get('key_alias'),
        'models': sorted(key.get('models') or []),
        'max_budget': key.get('max_budget'),
        'tpm_limit': key.get('tpm_limit'),
        'rpm_limit': key.get('rpm_limit'),
        'max_parallel_requests': key.get('max_parallel_requests'),
        'duration': key.get('duration'),
        'user_id': key.get('user_id'),
        'team_id': key.get('team_id'),
        'tags': sorted(key.get('tags') or []),
    }


def normalize_user(user):
    """Normalize user data for comparison."""
    if user is None:
        return None

    return {
        'user_id': user.get('user_id'),
        'user_email': user.get('user_email'),
        'user_role': user.get('user_role'),
        'user_alias': user.get('user_alias'),
        'max_budget': user.get('max_budget'),
        'models': sorted(user.get('models') or []),
    }


def lists_equal(list1, list2):
    """Compare two lists ignoring order."""
    if list1 is None:
        list1 = []
    if list2 is None:
        list2 = []
    return sorted(list1) == sorted(list2)
