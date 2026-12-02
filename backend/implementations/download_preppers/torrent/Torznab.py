# -*- coding: utf-8 -*-

from backend.base.custom_exceptions import (DownloadLinkBroken,
                                            EnqueuingDownloadFailure)
from backend.base.definitions import (DownloadService, DownloadType,
                                      EnqueuingDownloadFailureReason)
from backend.implementations.download_clients.Torznab import TorznabDownload
from backend.implementations.download_prepper_manager import DownloadPreppers
from backend.implementations.download_preppers.usenet.Newznab import \
    NewznabPrepper
from backend.implementations.external_clients.torrent.common import \
    fetch_torrent


@DownloadPreppers.register_prepper(DownloadType.TORRENT, "Torznab")
class TorznabPrepper(NewznabPrepper):
    "Prepares a torrent from a Torznab indexer, like an NZB from Newznab"

    download_class = TorznabDownload
    download_service = DownloadService.TORRENT

    def _fetch_release_title(self) -> str:
        # Only when the title isn't known from a recent search
        try:
            return fetch_torrent(self.link)[2]
        except DownloadLinkBroken:
            raise EnqueuingDownloadFailure(
                EnqueuingDownloadFailureReason.LINK_BROKEN
            )
