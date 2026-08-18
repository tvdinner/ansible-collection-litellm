# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type


class ModuleDocFragment:

    DOCUMENTATION = r'''
options:
    litellm_url:
        description:
            - Base URL of the LiteLLM proxy instance.
            - For example, C(https://litellm.example.com).
        type: str
        required: true
    litellm_api_key:
        description:
            - Master API key for authenticating with LiteLLM.
            - This is the LITELLM_MASTER_KEY configured on the proxy.
        type: str
        required: true
    validate_certs:
        description:
            - Whether to validate SSL certificates.
        type: bool
        default: true
    timeout:
        description:
            - Request timeout in seconds.
        type: int
        default: 30
notes:
    - This module requires the LiteLLM proxy API to be accessible.
    - The master key is set via LITELLM_MASTER_KEY environment variable on the proxy.
'''
