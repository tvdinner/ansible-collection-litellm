#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: api_key_info
short_description: Get API key info from LiteLLM
description:
    - Retrieve information about API keys in LiteLLM proxy.
    - Can look up by key string, key alias, user ID, or team ID.
version_added: "1.0.0"
author:
    - Joe Stump (@joestump)
extends_documentation_fragment:
    - tvdinner.litellm.litellm
options:
    key:
        description:
            - Actual API key string to look up.
        type: str
        no_log: true
    key_alias:
        description:
            - Look up keys by alias.
        type: str
    user_id:
        description:
            - Filter keys by user ID.
        type: str
    team_id:
        description:
            - Filter keys by team ID.
        type: str
'''

EXAMPLES = r'''
- name: Get info about a specific key
  tvdinner.litellm.api_key_info:
    litellm_url: https://litellm.example.com
    litellm_api_key: "{{ litellm_master_key }}"
    key: "sk-..."
  register: key_info

- name: List keys by alias
  tvdinner.litellm.api_key_info:
    litellm_url: https://litellm.example.com
    litellm_api_key: "{{ litellm_master_key }}"
    key_alias: mealie-key
  register: keys
'''

RETURN = r'''
keys:
    description: List of matching API key objects.
    returned: always
    type: list
    elements: dict
key:
    description: Single key info (when looking up by key string).
    returned: when key parameter is used
    type: dict
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.tvdinner.litellm.plugins.module_utils.common import (
    litellm_argument_spec,
    get_client_from_module,
)
from ansible_collections.tvdinner.litellm.plugins.module_utils.client import LiteLLMError


def run_module():
    argument_spec = litellm_argument_spec()
    argument_spec.update(
        key=dict(type='str', no_log=True, default=None),
        key_alias=dict(type='str', default=None),
        user_id=dict(type='str', default=None),
        team_id=dict(type='str', default=None),
    )

    module = AnsibleModule(
        argument_spec=argument_spec,
        supports_check_mode=True,
        mutually_exclusive=[
            ('key', 'key_alias'),
            ('key', 'user_id'),
            ('key', 'team_id'),
        ],
    )

    result = dict(changed=False)

    try:
        client = get_client_from_module(module)

        if module.params['key']:
            info = client.get_key_info(module.params['key'])
            result['key'] = info
        else:
            keys = client.list_keys(
                key_alias=module.params['key_alias'],
                user_id=module.params['user_id'],
                team_id=module.params['team_id'],
            )
            if isinstance(keys, list):
                result['keys'] = keys
            elif isinstance(keys, dict):
                result['keys'] = keys.get('keys', [])
            else:
                result['keys'] = []

        module.exit_json(**result)

    except LiteLLMError as e:
        module.fail_json(msg=str(e), **result)


def main():
    run_module()


if __name__ == '__main__':
    main()
