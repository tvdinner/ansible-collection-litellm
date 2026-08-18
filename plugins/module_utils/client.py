# -*- coding: utf-8 -*-
# Copyright: (c) 2024-2026, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

from ansible_collections.tvdinner.core.plugins.module_utils.client import (
    AUTH_BEARER, RESTClient,
    TVDinnerError as LiteLLMError,
)


class LiteLLMClient(RESTClient):
    """litellm API client built on the shared tvdinner.core RESTClient.

    Auth, JSON handling, timeouts, TLS verification and error mapping are
    inherited; this class only carries the product endpoints.
    """

    def __init__(self, url, token, **kwargs):
        super(LiteLLMClient, self).__init__(url, token, auth_style=AUTH_BEARER, **kwargs)

    # ========== Key Methods ==========

    def generate_key(self, data):
        """POST /key/generate - Create a new API key."""
        return self.request('POST', '/key/generate', data=data)

    def update_key(self, data):
        """POST /key/update - Update an existing API key."""
        return self.request('POST', '/key/update', data=data)

    def delete_keys(self, keys):
        """POST /key/delete - Delete API keys."""
        return self.request('POST', '/key/delete', data={'keys': keys})

    def get_key_info(self, key):
        """GET /key/info - Get info about a specific key."""
        return self.request('GET', '/key/info', params={'key': key})

    def list_keys(self, key_alias=None, user_id=None, team_id=None):
        """GET /key/list - List keys with optional filters."""
        params = {
            'return_full_object': 'true',
        }
        if key_alias is not None:
            params['key_alias'] = key_alias
        if user_id is not None:
            params['user_id'] = user_id
        if team_id is not None:
            params['team_id'] = team_id
        return self.request('GET', '/key/list', params=params)

    # ========== User Methods ==========

    def create_user(self, data):
        """POST /user/new - Create a new user."""
        return self.request('POST', '/user/new', data=data)

    def update_user(self, data):
        """POST /user/update - Update an existing user."""
        return self.request('POST', '/user/update', data=data)

    def delete_users(self, user_ids):
        """POST /user/delete - Delete users."""
        return self.request('POST', '/user/delete', data={'user_ids': user_ids})

    def get_user_info(self, user_id):
        """GET /user/info - Get user info."""
        try:
            return self.request('GET', '/user/info', params={'user_id': user_id})
        except LiteLLMError as e:
            if e.status_code == 404:
                return None
            raise

