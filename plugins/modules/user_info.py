#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: user_info
short_description: Get user info from LiteLLM
description:
    - Retrieve information about a user in LiteLLM proxy.
version_added: "1.0.0"
author:
    - Joe Stump (@joestump)
extends_documentation_fragment:
    - tvdinner.litellm.litellm
options:
    user_id:
        description:
            - User ID to look up.
        type: str
        required: true
'''

EXAMPLES = r'''
- name: Get user info
  tvdinner.litellm.user_info:
    litellm_url: https://litellm.example.com
    litellm_api_key: "{{ litellm_master_key }}"
    user_id: joe@example.com
  register: user_info
'''

RETURN = r'''
user:
    description: The user object.
    returned: when user exists
    type: dict
exists:
    description: Whether the user was found.
    returned: always
    type: bool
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
        user_id=dict(type='str', required=True),
    )

    module = AnsibleModule(
        argument_spec=argument_spec,
        supports_check_mode=True,
    )

    result = dict(changed=False, exists=False)

    try:
        client = get_client_from_module(module)
        user_id = module.params['user_id']

        info = client.get_user_info(user_id)
        if info:
            result['exists'] = True
            user = info.get('user_info', info) if isinstance(info, dict) else info
            result['user'] = user
        else:
            result['exists'] = False

        module.exit_json(**result)

    except LiteLLMError as e:
        if e.status_code == 404:
            result['exists'] = False
            module.exit_json(**result)
        module.fail_json(msg=str(e), **result)


def main():
    run_module()


if __name__ == '__main__':
    main()
