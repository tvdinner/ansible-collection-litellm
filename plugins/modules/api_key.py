#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: api_key
short_description: Manage API keys in LiteLLM
description:
    - Create, update, or delete API keys in LiteLLM proxy.
    - Uses key_alias for idempotent lookups.
    - The actual secret token (sk-...) is only returned on initial generation.
version_added: "1.0.0"
author:
    - Joe Stump (@joestump)
extends_documentation_fragment:
    - tvdinner.litellm.litellm
options:
    key_alias:
        description:
            - Unique alias for the API key.
            - Used for idempotent lookups.
        type: str
        required: true
    state:
        description:
            - Whether the key should exist or not.
        type: str
        choices: ['present', 'absent']
        default: present
    models:
        description:
            - List of allowed models for this key.
            - Empty list means all models.
        type: list
        elements: str
    max_budget:
        description:
            - Maximum budget (spend limit) for this key.
        type: float
    duration:
        description:
            - Key expiry duration (e.g. "30d", "365d").
        type: str
    user_id:
        description:
            - Associate key with a user.
        type: str
    team_id:
        description:
            - Associate key with a team.
        type: str
    metadata:
        description:
            - Custom metadata dict for the key.
        type: dict
    tpm_limit:
        description:
            - Tokens per minute limit.
        type: int
    rpm_limit:
        description:
            - Requests per minute limit.
        type: int
    max_parallel_requests:
        description:
            - Maximum concurrent requests.
        type: int
    tags:
        description:
            - Tags for the key.
        type: list
        elements: str
'''

EXAMPLES = r'''
- name: Create an API key for a service
  tvdinner.litellm.api_key:
    litellm_url: https://litellm.example.com
    litellm_api_key: "{{ litellm_master_key }}"
    key_alias: mealie-key
    models:
      - gpt-4o
      - gpt-4o-mini
  register: api_key

- name: Use the generated token
  debug:
    msg: "Token: {{ api_key.key.token }}"
  when: api_key.changed

- name: Delete an API key
  tvdinner.litellm.api_key:
    litellm_url: https://litellm.example.com
    litellm_api_key: "{{ litellm_master_key }}"
    key_alias: old-key
    state: absent
'''

RETURN = r'''
key:
    description: The API key object.
    returned: when state is present
    type: dict
    contains:
        token:
            description: The secret API key (sk-...). Only returned on initial generation.
            type: str
        key_alias:
            description: The key alias.
            type: str
        key_name:
            description: Hashed key name for subsequent lookups.
            type: str
        models:
            description: List of allowed models.
            type: list
        max_budget:
            description: Spend limit.
            type: float
'''

import json
import os

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.tvdinner.litellm.plugins.module_utils.common import (
    litellm_argument_spec,
    get_client_from_module,
    lists_equal,
)
from ansible_collections.tvdinner.litellm.plugins.module_utils.client import LiteLLMError

CACHE_DIR = os.path.expanduser('~/.cache/litellm-ansible')
CACHE_FILE = os.path.join(CACHE_DIR, 'tokens.json')


def _load_token_cache():
    """Load the local token cache from disk."""
    if not os.path.exists(CACHE_FILE):
        return {}
    try:
        with open(CACHE_FILE, 'r') as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {}


def _save_token_cache(cache):
    """Save the local token cache to disk."""
    os.makedirs(CACHE_DIR, mode=0o700, exist_ok=True)
    with open(CACHE_FILE, 'w') as f:
        json.dump(cache, f)
    os.chmod(CACHE_FILE, 0o600)


def _cache_token(key_alias, token):
    """Cache an sk-... token for a key alias."""
    if not token or not token.startswith('sk-'):
        return
    cache = _load_token_cache()
    cache[key_alias] = token
    _save_token_cache(cache)


def _get_cached_token(key_alias):
    """Retrieve a cached sk-... token for a key alias."""
    cache = _load_token_cache()
    return cache.get(key_alias)


def _remove_cached_token(key_alias):
    """Remove a cached token when a key is deleted."""
    cache = _load_token_cache()
    if key_alias in cache:
        del cache[key_alias]
        _save_token_cache(cache)


def find_key_by_alias(client, key_alias):
    """Find an existing key by its alias."""
    try:
        keys = client.list_keys(key_alias=key_alias)
    except LiteLLMError:
        return None

    if not keys:
        return None

    # list_keys returns a list; find exact alias match
    if isinstance(keys, list):
        for key in keys:
            if key.get('key_alias') == key_alias:
                return key
    elif isinstance(keys, dict):
        # Some versions return {'keys': [...]}
        key_list = keys.get('keys', [])
        for key in key_list:
            if key.get('key_alias') == key_alias:
                return key

    return None


def key_needs_update(existing, module):
    """Check if key needs to be updated based on module params."""
    params = module.params

    if params['models'] is not None:
        if not lists_equal(existing.get('models'), params['models']):
            return True

    if params['max_budget'] is not None:
        if existing.get('max_budget') != params['max_budget']:
            return True

    if params['tpm_limit'] is not None:
        if existing.get('tpm_limit') != params['tpm_limit']:
            return True

    if params['rpm_limit'] is not None:
        if existing.get('rpm_limit') != params['rpm_limit']:
            return True

    if params['max_parallel_requests'] is not None:
        if existing.get('max_parallel_requests') != params['max_parallel_requests']:
            return True

    if params['tags'] is not None:
        if not lists_equal(existing.get('tags'), params['tags']):
            return True

    if params['metadata'] is not None:
        existing_meta = existing.get('metadata') or {}
        if existing_meta != params['metadata']:
            return True

    return False


def build_update_data(existing, module):
    """Build update payload from module params."""
    params = module.params
    data = {'key': existing['token']}

    if params['models'] is not None:
        data['models'] = params['models']
    if params['max_budget'] is not None:
        data['max_budget'] = params['max_budget']
    if params['tpm_limit'] is not None:
        data['tpm_limit'] = params['tpm_limit']
    if params['rpm_limit'] is not None:
        data['rpm_limit'] = params['rpm_limit']
    if params['max_parallel_requests'] is not None:
        data['max_parallel_requests'] = params['max_parallel_requests']
    if params['tags'] is not None:
        data['tags'] = params['tags']
    if params['metadata'] is not None:
        data['metadata'] = params['metadata']

    return data


def build_generate_data(module):
    """Build key generation payload from module params."""
    params = module.params
    data = {'key_alias': params['key_alias']}

    if params['models'] is not None:
        data['models'] = params['models']
    if params['max_budget'] is not None:
        data['max_budget'] = params['max_budget']
    if params['duration'] is not None:
        data['duration'] = params['duration']
    if params['user_id'] is not None:
        data['user_id'] = params['user_id']
    if params['team_id'] is not None:
        data['team_id'] = params['team_id']
    if params['tpm_limit'] is not None:
        data['tpm_limit'] = params['tpm_limit']
    if params['rpm_limit'] is not None:
        data['rpm_limit'] = params['rpm_limit']
    if params['max_parallel_requests'] is not None:
        data['max_parallel_requests'] = params['max_parallel_requests']
    if params['metadata'] is not None:
        data['metadata'] = params['metadata']
    if params['tags'] is not None:
        data['tags'] = params['tags']

    return data


def run_module():
    argument_spec = litellm_argument_spec()
    argument_spec.update(
        key_alias=dict(type='str', required=True),
        state=dict(type='str', choices=['present', 'absent'], default='present'),
        models=dict(type='list', elements='str', default=[]),
        max_budget=dict(type='float', default=None),
        duration=dict(type='str', default=None),
        user_id=dict(type='str', default=None),
        team_id=dict(type='str', default=None),
        metadata=dict(type='dict', default=None),
        tpm_limit=dict(type='int', default=None),
        rpm_limit=dict(type='int', default=None),
        max_parallel_requests=dict(type='int', default=None),
        tags=dict(type='list', elements='str', default=None),
    )

    module = AnsibleModule(
        argument_spec=argument_spec,
        supports_check_mode=True,
    )

    result = dict(changed=False)

    try:
        client = get_client_from_module(module)
        key_alias = module.params['key_alias']
        state = module.params['state']

        existing = find_key_by_alias(client, key_alias)

        if state == 'absent':
            if existing:
                result['changed'] = True
                if not module.check_mode:
                    token = existing.get('token')
                    if token:
                        client.delete_keys([token])
                    _remove_cached_token(key_alias)
        else:
            if existing:
                if key_needs_update(existing, module):
                    result['changed'] = True
                    if not module.check_mode:
                        update_data = build_update_data(existing, module)
                        client.update_key(update_data)
                        # Re-fetch to get updated state
                        updated = find_key_by_alias(client, key_alias)
                        result['key'] = updated or existing
                    else:
                        result['key'] = existing
                else:
                    result['key'] = existing

                # Restore cached sk-... token if the API returned a hash
                if 'key' in result:
                    token = result['key'].get('token', '')
                    if token and not token.startswith('sk-'):
                        cached = _get_cached_token(key_alias)
                        if cached:
                            result['key']['token'] = cached
            else:
                # Generate new key
                result['changed'] = True
                if not module.check_mode:
                    gen_data = build_generate_data(module)
                    generated = client.generate_key(gen_data)
                    token = generated.get('key')
                    result['key'] = {
                        'token': token,
                        'key_alias': key_alias,
                        'key_name': generated.get('key_name'),
                        'models': generated.get('models', []),
                        'max_budget': generated.get('max_budget'),
                        'expires': generated.get('expires'),
                    }
                    # Cache the sk-... token for subsequent runs
                    _cache_token(key_alias, token)

        module.exit_json(**result)

    except LiteLLMError as e:
        module.fail_json(msg=str(e), **result)


def main():
    run_module()


if __name__ == '__main__':
    main()
