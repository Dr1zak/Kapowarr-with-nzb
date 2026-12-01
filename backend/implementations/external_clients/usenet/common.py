# -*- coding: utf-8 -*-

"""
Functionality shared by the usenet clients (NZBGet, SABnzbd)
"""

from hashlib import sha1
from os.path import basename
from re import compile
from time import time
from typing import Any, Dict, Union

from requests.exceptions import RequestException

from backend.base.custom_exceptions import ClientNotWorking, DownloadLinkBroken
from backend.base.definitions import BrokenClientReason, Constants
from backend.base.helpers import Session
from backend.base.logging import LOGGER
from backend.implementations.external_client_manager import (
    BaseExternalClient, synchronised)

DUPE_KEY_PREFIX = "kapowarr-"

non_alnum = compile(r'[^a-z0-9]')


def dupe_key(download_link: str) -> str:
    """Get a key that identifies the download in the usenet client, so that
    we can find it back after Kapowarr restarted instead of adding it again.

    Args:
        download_link (str): The link to the NZB file.

    Returns:
        str: The key.
    """
    return DUPE_KEY_PREFIX + sha1(download_link.encode()).hexdigest()[:24]


def _normalise(name: str) -> str:
    return non_alnum.sub('', name.lower())


def dedicated_folder(
    path: Union[str, None],
    job_name: str,
    client_name: str
) -> Union[str, None]:
    """Check that the folder the client put the files of a finished download
    in is dedicated to that download. Kapowarr deletes the folder after
    importing, so a shared folder must never be used.

    Args:
        path (Union[str, None]): The folder that the client reported.
        job_name (str): The name of the download in the client.
        client_name (str): The name of the client, for logging.

    Returns:
        Union[str, None]: The folder, or `None` if not safe/known.
    """
    if not path:
        return None

    folder_name = _normalise(basename(path.rstrip('/\\')))
    nzb_name = _normalise(job_name)
    if not nzb_name or not folder_name.startswith(nzb_name[:20]):
        LOGGER.error(
            "%s reported a download folder that is not specific to the "
            "download (%s). Make sure that every download gets its own "
            "folder (NZBGet: enable 'AppendNzbDir' in Settings > Paths). "
            "Files will not be imported.",
            client_name, path
        )
        return None

    return path


def fetch_nzb(download_link: str) -> bytes:
    """Grab the NZB file ourselves, so that the usenet client doesn't need
    access to the indexer and we can detect broken links.

    Args:
        download_link (str): The link to the NZB file.

    Raises:
        DownloadLinkBroken: The link doesn't lead to an NZB file.
        ClientNotWorking: The indexer refused to supply the NZB file (e.g.
            because the download limit is reached), which is not the fault of
            the release.

    Returns:
        bytes: The content of the NZB file.
    """
    try:
        with Session() as session:
            response = session.get(download_link)

    except RequestException:
        raise DownloadLinkBroken(download_link)

    if response.status_code in (404, 410):
        raise DownloadLinkBroken(download_link)

    if response.ok and b'<nzb' in response.content[:4096]:
        return response.content

    if not response.ok or b'<error' in response.content[:4096]:
        LOGGER.error(
            "Indexer refused to supply NZB: %s",
            response.text[:500]
        )
        if response.status_code == 429 or 'limit' in response.text.lower():
            raise ClientNotWorking(BrokenClientReason.RATE_LIMITED)
        raise ClientNotWorking(BrokenClientReason.ACCESS_DENIED)

    raise DownloadLinkBroken(download_link)


class UsenetClient(BaseExternalClient):
    """
    Base of the usenet clients. The statuses of all downloads are fetched at
    once and cached for a short time, as every download polls separately.
    """

    def __init__(self, client_id: int) -> None:
        super().__init__(client_id)
        self.last_update: float = 0.0
        self.statuses: Dict[str, Union[Dict[str, Any], None]] = {}
        return

    def _update_statuses(self) -> None:
        "Fetch the statuses of all downloads in `self.statuses`"
        raise NotImplementedError

    @synchronised
    def get_download(self, download_id: str) -> Union[Dict[str, Any], None]:
        if (
            download_id not in self.statuses
            or self.last_update + Constants.EXTERNAL_CLIENT_UPDATE_INTERVAL
                < time()
        ):
            self.statuses.setdefault(download_id, None)
            self._update_statuses()

        return self.statuses[download_id]

    def on_shutdown(self) -> None:
        return
