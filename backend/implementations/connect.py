# -*- coding: utf-8 -*-

"""
Connections to other services: notifications via a webhook (e.g. Discord),
and telling a comic server (Komga or Kavita) to scan for new files.
"""

from threading import Lock, Thread, Timer
from typing import Union
from urllib.parse import urlsplit

import requests

from backend.base.logging import LOGGER
from backend.internals.settings import Settings

MEDIA_SERVERS = ('komga', 'kavita')

SCAN_DELAY = 30
"Seconds to wait after an import before scanning, to group imports"

REQUEST_TIMEOUT = 30

_scan_timer: Union[Timer, None] = None
_scan_lock = Lock()


# region Notifications
def _send_webhook(url: str, event: str, message: str) -> None:
    if urlsplit(url).netloc.endswith(('discord.com', 'discordapp.com')):
        body = {'content': message}
    else:
        # 'text' makes it work with Slack-style webhooks too
        body = {'event': event, 'message': message, 'text': message}

    try:
        requests.post(
            url, json=body, timeout=REQUEST_TIMEOUT
        ).raise_for_status()
    except requests.RequestException as e:
        LOGGER.warning('Sending notification failed: %s', e)
    return


def notify(event: str, message: str) -> None:
    """Send a notification, if a webhook is set. Doesn't block.

    Args:
        event (str): What happened, e.g. 'grabbed', 'imported', 'failed' or
            'problem'.
        message (str): The text of the notification.
    """
    url = Settings().sv.notification_webhook_url
    if url:
        Thread(
            target=_send_webhook,
            args=(url, event, message),
            name='NotificationThread',
            daemon=True
        ).start()
    return


# region Media servers
def scan_media_server_now(server: str, url: str, api_key: str) -> None:
    """Tell Komga or Kavita to scan its libraries.

    Args:
        server (str): 'komga' or 'kavita'.
        url (str): The base URL of the server.
        api_key (str): The API key.

    Raises:
        requests.RequestException: The server can't be reached or refused.
    """
    headers = {'X-API-Key': api_key}
    if server == 'komga':
        response = requests.get(
            f'{url}/api/v1/libraries', headers=headers, timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        for library in response.json():
            requests.post(
                f'{url}/api/v1/libraries/{library["id"]}/scan',
                headers=headers, timeout=REQUEST_TIMEOUT
            ).raise_for_status()

    else:
        requests.post(
            f'{url}/api/Library/scan-all',
            headers=headers, timeout=REQUEST_TIMEOUT
        ).raise_for_status()
    return


def _scan(server: str, url: str, api_key: str) -> None:
    try:
        scan_media_server_now(server, url, api_key)
        LOGGER.info('Asked %s to scan for new files', server)
    except (requests.RequestException, ValueError, KeyError) as e:
        LOGGER.warning('Asking %s to scan failed: %s', server, e)
    return


def scan_media_server() -> None:
    """Ask the comic server (if set) to scan for new files, after a short
    delay so that many imports at once lead to one scan.
    """
    global _scan_timer

    settings = Settings().sv
    if not settings.media_server:
        return

    with _scan_lock:
        if _scan_timer is not None:
            _scan_timer.cancel()
        _scan_timer = Timer(
            SCAN_DELAY,
            _scan,
            args=(
                settings.media_server,
                settings.media_server_url,
                settings.media_server_api_key
            )
        )
        _scan_timer.daemon = True
        _scan_timer.start()
    return
