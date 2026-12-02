# -*- coding: utf-8 -*-

"""
Torznab indexer client: the torrent version of Newznab. Works with Prowlarr,
Jackett and any other Torznab compatible API.
"""

from typing import Any, Dict, List

from backend.base.definitions import (DownloadType, IndexerClientField as ICF,
                                      SearchResultData)
from backend.implementations.indexer_client_manager import IndexerClients
from backend.implementations.indexer_clients.usenet.Newznab import \
    NewznabIndexer


@IndexerClients.register_client(
    DownloadType.TORRENT, 'Torznab',
    (ICF.TITLE, ICF.ENABLED, ICF.URL, ICF.API_KEY, ICF.CATEGORIES),
    allow_multiple_instances=True
)
class TorznabIndexer(NewznabIndexer):
    def _format_results(
        self,
        items: List[Dict[str, Any]]
    ) -> List[SearchResultData]:
        # A torrent without seeders can't be downloaded
        return super()._format_results([
            item for item in items if item['seeders'] != 0
        ])
