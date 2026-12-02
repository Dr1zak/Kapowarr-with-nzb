# -*- coding: utf-8 -*-

from os.path import basename, join
from threading import Event
from typing import Tuple, Union

from backend.base.custom_exceptions import IssueNotFound
from backend.base.definitions import (DownloadClientIdentifier,
                                      DownloadService, DownloadState,
                                      DownloadType, ExternalDownloadClient)
from backend.base.helpers import force_suffix
from backend.base.logging import LOGGER
from backend.implementations.download_client_manager import DownloadClients
from backend.implementations.download_clients.Torrent import TorrentDownload
from backend.implementations.external_client_manager import ExternalClients
from backend.implementations.naming import generate_issue_name
from backend.implementations.remote_mapping import RemoteMappings
from backend.implementations.volumes import Volume
from backend.internals.settings import Settings


@DownloadClients.register_client(DownloadClientIdentifier.USENET)
class UsenetDownload(TorrentDownload):
    """
    A download of an NZB file using an external usenet client (e.g. NZBGet).
    Works like a torrent download, except for finding the name and the folder.
    """

    client_download_type = DownloadType.USENET
    "The type of client to send the download to"

    def __init__(
        self,
        download_link: str,

        volume_id: int,
        covered_issues: Union[float, Tuple[float, float], None],

        download_service: DownloadService,
        source_name: str,

        web_link: Union[str, None],
        web_title: Union[str, None],
        web_sub_title: Union[str, None],

        forced_match: bool = False,
        external_client: Union[ExternalDownloadClient, None] = None
    ) -> None:
        LOGGER.debug('Creating usenet download: %s', web_title)

        settings = Settings().sv
        volume = Volume(volume_id)

        self._download_link = self._pure_link = download_link
        self._volume_id = volume_id
        self._issue_id = None
        self._covered_issues = covered_issues
        self._download_service = download_service
        self._source_name = source_name
        self._web_link = web_link
        self._web_title = web_title
        self._web_sub_title = web_sub_title

        self._id = None
        self._state = DownloadState.QUEUED_STATE
        self._progress = 0.0
        self._speed = 0.0
        self._size = -1
        self._download_thread = None
        self._download_folder = settings.download_folder
        self._sleep_event = Event()

        self._external_id: Union[str, None] = None
        if external_client:
            self._external_client = external_client
        else:
            # Raises ExternalClientNotFound if there's no client of the type
            self._external_client = ExternalClients.get_least_used_client(
                self.client_download_type
            )

        try:
            if isinstance(covered_issues, float):
                self._issue_id = volume.get_issue_from_number(covered_issues).id

        except IssueNotFound as e:
            if not forced_match:
                raise e

        self._filename_body = ''
        if settings.rename_downloaded_files:
            try:
                self._filename_body = generate_issue_name(
                    volume.get_data(),
                    covered_issues
                )

            except IssueNotFound as e:
                if not forced_match:
                    raise e

        if not self._filename_body:
            self._filename_body = web_title or 'Kapowarr download'

        self._title = basename(self._filename_body)

        # Placeholder until the client reports where it put the files
        self._files = [join(self._download_folder, self._title)]
        return

    def update_status(self) -> None:
        if not self.external_id:
            return

        status = self.external_client.get_download(self.external_id)
        if not status:
            if status is None:
                if self._state != DownloadState.CANCELED_STATE:
                    LOGGER.warning(
                        "Download '%s' is not found in %s anymore. If it "
                        "wasn't removed there, make sure the client keeps "
                        "finished downloads in its history.",
                        self.title, self.external_client.title
                    )
                self._state = DownloadState.CANCELED_STATE
            return

        self._progress = status['progress']
        self._speed = status['speed']
        self._size = status['size']

        if status.get('path'):
            client_id = self._external_client.id
            path = RemoteMappings.remote_to_local(client_id, status['path'])
            if force_suffix(status['path']) == force_suffix(
                RemoteMappings.local_to_remote(
                    client_id, self._download_folder
                )
            ) or force_suffix(path) == force_suffix(self._download_folder):
                # E.g. a torrent without its own folder. Never import (and
                # so delete) the whole download folder.
                LOGGER.error(
                    "The files of '%s' are not in their own folder. Files "
                    "will not be imported.", self.title
                )
            else:
                self._files = [path]

        if self.state not in (
            DownloadState.CANCELED_STATE,
            DownloadState.SHUTDOWN_STATE
        ):
            self._state = status['state']

        return
