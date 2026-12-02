# -*- coding: utf-8 -*-

from backend.base.definitions import DownloadClientIdentifier, DownloadType
from backend.implementations.download_client_manager import DownloadClients
from backend.implementations.download_clients.Usenet import UsenetDownload


@DownloadClients.register_client(DownloadClientIdentifier.TORZNAB)
class TorznabDownload(UsenetDownload):
    """
    A download of a torrent from a Torznab indexer, using a torrent client.
    Like a usenet download, the name is known from the indexer and the
    folder is reported by the client.
    """

    client_download_type = DownloadType.TORRENT
