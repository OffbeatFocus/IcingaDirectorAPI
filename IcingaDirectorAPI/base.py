# -*- coding: utf-8 -*-
"""
Icinga Director API client base
"""

import logging
from typing import NamedTuple, Optional
from urllib.parse import urljoin

import requests

from IcingaDirectorAPI.exceptions import IcingaDirectorApiRequestException

LOG = logging.getLogger(__name__)


class WriteResult(NamedTuple):
    """
    outcome of a write request against the Director API

    The Director answers 201 for a created and 200 for a modified object, and
    304 when the request changed nothing. In the latter case ``object`` is
    None, as the response carries no body.
    """

    changed: bool
    object: Optional[dict]


def _safe_json(response: requests.Response):
    """
    decode the body, or return its text when it is not JSON

    Error responses are not guaranteed to be JSON.
    """

    try:
        return response.json()
    except ValueError:
        return response.text


class Base:  # pylint: disable=too-few-public-methods
    """
    Icinga Director API Base Class
    """

    base_url_path = None

    def __init__(self, manager):
        """
        initialize object
        """

        self.manager = manager

    def _create_session(self) -> requests.Session:
        """
        create a session object
        """

        session = requests.Session()
        session.auth = (self.manager.username, self.manager.password)
        session.headers = {'Accept': 'application/json'}

        return session

    def _request(self,
                 method: str,
                 url_path: str,
                 payload: dict = None) -> Optional[dict]:
        """
        make the request and return the body

        :param method: the HTTP method
        :type method: string
        :param url_path: the requested url path
        :type url_path: string
        :param payload: the payload to send
        :type payload: dictionary
        :returns: the response as json, None when the API reported "not modified"
        :rtype: dictionary or None
        """

        request_url = urljoin(self.manager.url, url_path)
        LOG.debug("Request URL: %s", request_url)

        # create session
        session = self._create_session()

        # create arguments for the request
        request_args = {
            'url': request_url,
            'verify': self.manager.verify,
        }
        if self.manager.timeout:
            request_args['timeout'] = self.manager.timeout
        if payload:
            request_args['json'] = payload

        # do the request
        response = session.request(method, **request_args)

        # 304 Not Modified is a success: the write was a no-op. It falls
        # outside the 2xx range, so it has to be handled before the error
        # check. The body is empty, hence the None.
        if response.status_code == 304:
            LOG.debug("Nothing changed: %s %s", method, request_url)
            return None

        if not 200 <= response.status_code <= 299:
            raise IcingaDirectorApiRequestException(
                f'Request "{response.url}" failed with status {response.status_code}:'
                f' {response.text}', _safe_json(response))

        return _safe_json(response)

    def _write(self,
               method: str,
               url_path: str,
               payload: dict = None) -> WriteResult:
        """
        make a write request and report whether it changed anything

        :param method: the HTTP method
        :type method: string
        :param url_path: the requested url path
        :type url_path: string
        :param payload: the payload to send
        :type payload: dictionary
        :returns: whether the object was changed, and the object itself
        :rtype: WriteResult
        """

        result = self._request(method, url_path, payload)

        return WriteResult(changed=result is not None, object=result)
