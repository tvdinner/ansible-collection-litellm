#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: user
short_description: Manage users in LiteLLM
description:
    - Create, update, or delete users in LiteLLM proxy.
    - Idempotent based on user_id.
version_added: "1.0.0"
author:
    - Joe Stump (@joestump)
extends_documentation_fragment:
    - tvdinner.litellm.litellm
options:
    user_id:
        description:
            - Unique user identifier.
        type: str
        required: true
    state:
        description:
            - Whether the user should exist or not.
        type: str
        choices: ['present', 'absent']
        default: present
    user_email:
        description:
            - User email address.
        type: str
    user_role:
        description:
            - User role in LiteLLM.
        type: str
        choices: ['proxy_admin', 'proxy_admin_viewer', 'internal_user', 'internal_user_viewer']
    user_alias:
        description:
            - Display name for the user.
        type: str
    max_budget:
        description:
            - Maximum budget (spend limit) for this user.
        type: float
    models:
        description:
            - List of allowed models for this user.
        type: list
        elements: str
    auto_create_key:
        description:
            - Whether to auto-create an API key with the user.
        type: bool
        default: true
'''

EXAMPLES = r'''
- name: Create an admin user
  tvdinner.litellm.user:
    litellm_url: https://litellm.example.com
    litellm_api_key: "{{ litellm_master_key }}"
    user_id: joe@example.com
    user_email: joe@example.com
    user_role: proxy_admin
  register: user

- name: Create a limited user
  tvdinner.litellm.user:
    litellm_url: https://litellm.example.com
    litellm_api_key: "{{ litellm_master_key }}"
    user_id: service-account
    user_role: internal_user
    models:
      - gpt-4o
    max_budget: 100.0

- name: Delete a user
  tvdinner.litellm.user:
    litellm_url: https://litellm.example.com
    litellm_api_key: "{{ litellm_master_key }}"
    user_id: old-user
    state: absent
'''

RETURN = r'''
user:
    description: The user object.
    returned: when state is present
    type: dict
    contains:
        user_id:
            description: The user ID.
            type: str
        user_email:
            description: The user email.
            type: str
        user_role:
            description: The user role.
            type: str
        max_budget:
            description: Spend limit.
            type: float
        models:
            description: Allowed models.
            type: list
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.tvdinner.litellm.plugins.module_utils.common import (
    litellm_argument_spec,
    get_client_from_module,
    lists_equal,
)
from ansible_collections.tvdinner.litellm.plugins.module_utils.client import LiteLLMError


def user_needs_update(existing, module):
    """Check if user needs to be updated based on module params."""
    params = module.params
    # existing may be nested under 'user_info'
    user = existing.get('user_info', existing) if isinstance(existing, dict) else existing

    if params['user_email'] is not None:
        if user.get('user_email') != params['user_email']:
            return True

    if params['user_role'] is not None:
        if user.get('user_role') != params['user_role']:
            return True

    if params['user_alias'] is not None:
        if user.get('user_alias') != params['user_alias']:
            return True

    if params['max_budget'] is not None:
        if user.get('max_budget') != params['max_budget']:
            return True

    if params['models'] is not None:
        if not lists_equal(user.get('models'), params['models']):
            return True

    return False


def build_user_data(module, for_update=False):
    """Build user payload from module params."""
    params = module.params
    data = {'user_id': params['user_id']}

    if params['user_email'] is not None:
        data['user_email'] = params['user_email']
    if params['user_role'] is not None:
        data['user_role'] = params['user_role']
    if params['user_alias'] is not None:
        data['user_alias'] = params['user_alias']
    if params['max_budget'] is not None:
        data['max_budget'] = params['max_budget']
    if params['models'] is not None:
        data['models'] = params['models']
    if not for_update:
        data['auto_create_key'] = params['auto_create_key']

    return data


def run_module():
    argument_spec = litellm_argument_spec()
    argument_spec.update(
        user_id=dict(type='str', required=True),
        state=dict(type='str', choices=['present', 'absent'], default='present'),
        user_email=dict(type='str', default=None),
        user_role=dict(type='str', choices=[
            'proxy_admin', 'proxy_admin_viewer',
            'internal_user', 'internal_user_viewer',
        ], default=None),
        user_alias=dict(type='str', default=None),
        max_budget=dict(type='float', default=None),
        models=dict(type='list', elements='str', default=None),
        auto_create_key=dict(type='bool', default=True),
    )

    module = AnsibleModule(
        argument_spec=argument_spec,
        supports_check_mode=True,
    )

    result = dict(changed=False)

    try:
        client = get_client_from_module(module)
        user_id = module.params['user_id']
        state = module.params['state']

        existing = client.get_user_info(user_id)

        if state == 'absent':
            if existing:
                result['changed'] = True
                if not module.check_mode:
                    client.delete_users([user_id])
        else:
            if existing:
                if user_needs_update(existing, module):
                    result['changed'] = True
                    if not module.check_mode:
                        update_data = build_user_data(module, for_update=True)
                        updated = client.update_user(update_data)
                        result['user'] = updated
                    else:
                        user = existing.get('user_info', existing) if isinstance(existing, dict) else existing
                        result['user'] = user
                else:
                    user = existing.get('user_info', existing) if isinstance(existing, dict) else existing
                    result['user'] = user
            else:
                # Create new user
                result['changed'] = True
                if not module.check_mode:
                    user_data = build_user_data(module)
                    created = client.create_user(user_data)
                    result['user'] = created

        module.exit_json(**result)

    except LiteLLMError as e:
        # Handle 409 conflict (user already exists) gracefully
        if e.status_code == 409:
            # User exists but get_user_info may have failed; try update
            try:
                update_data = build_user_data(module, for_update=True)
                updated = client.update_user(update_data)
                result['changed'] = True
                result['user'] = updated
                module.exit_json(**result)
            except LiteLLMError as e2:
                module.fail_json(msg=str(e2), **result)
        module.fail_json(msg=str(e), **result)


def main():
    run_module()


if __name__ == '__main__':
    main()
