# -*- coding: utf-8 -*-

"""
Syncing indexers from Prowlarr. Prowlarr can't push to Kapowarr (it's not one
of its app types), so Kapowarr pulls the list of indexers from Prowlarr and
adds each one through the Newznab/Torznab proxy of Prowlarr.
"""

from typing import Any, Dict, List, Tuple

import requests

from backend.base.custom_exceptions import (ClientNotWorking,
                                            CredentialInvalid,
                                            InvalidKeyValue)
from backend.base.definitions import DownloadType, IndexerClient
from backend.base.logging import LOGGER
from backend.implementations.indexer_client_manager import IndexerClients
from backend.internals.settings import Settings

COMICS_CATEGORY = 7030

PROTOCOLS = {
    'usenet': (DownloadType.USENET, 'Newznab'),
    'torrent': (DownloadType.TORRENT, 'Torznab')
}


def _has_comics(indexer: Dict[str, Any]) -> bool:
    "Whether the Prowlarr indexer has a category for comics"
    categories = (indexer.get('capabilities') or {}).get('categories') or []
    return any(
        cat.get('id') == COMICS_CATEGORY
        or 'comic' in (cat.get('name') or '').lower()
        for parent in categories
        for cat in (parent, *(parent.get('subCategories') or []))
    )


def _reason(e: Exception) -> str:
    "Readable reason of an indexer that failed its test"
    if isinstance(e, CredentialInvalid):
        return 'invalid API key'
    reason = getattr(e, 'reason', None)
    return getattr(reason, 'value', None) or 'not working'


def _fetch_indexers(url: str, api_key: str) -> List[Dict[str, Any]]:
    """Get the indexers from Prowlarr.

    Raises:
        InvalidKeyValue: Prowlarr can't be reached or the key is wrong.
    """
    try:
        response = requests.get(
            f'{url}/api/v1/indexer',
            headers={'X-Api-Key': api_key},
            timeout=30
        )
        response.raise_for_status()
        result = response.json()
        if not isinstance(result, list):
            raise ValueError
        return result

    except (requests.RequestException, ValueError):
        raise InvalidKeyValue('prowlarr_url', url)


def sync_prowlarr() -> Dict[str, List[str]]:
    """Make the indexers synced from Prowlarr match the enabled indexers in
    Prowlarr that have comics: add new ones, update changed ones and remove
    the ones that are gone.

    Raises:
        InvalidKeyValue: Prowlarr isn't set or can't be reached.

    Returns:
        Dict[str, List[str]]: The titles of the indexers that were added,
            updated, removed, skipped (no comics) and failed (with reason).
    """
    settings = Settings().sv
    url, api_key = settings.prowlarr_url, settings.prowlarr_api_key
    if not url or not api_key:
        raise InvalidKeyValue('prowlarr_url', url)

    result: Dict[str, List[str]] = {
        'added': [], 'updated': [], 'removed': [], 'skipped': [], 'failed': []
    }

    # Indexer URL (proxy of Prowlarr) -> (download type, client type, title)
    wanted: Dict[str, Tuple[DownloadType, str, str]] = {}
    for indexer in _fetch_indexers(url, api_key):
        if (
            not indexer.get('enable')
            or indexer.get('protocol') not in PROTOCOLS
        ):
            continue
        title = f"{indexer.get('name')} (Prowlarr)"
        if not _has_comics(indexer):
            result['skipped'].append(title)
            continue
        download_type, client_type = PROTOCOLS[indexer['protocol']]
        wanted[f"{url}/{indexer['id']}"] = (download_type, client_type, title)

    synced: Dict[str, IndexerClient] = {
        client.get_indexer_data()['url'].rstrip('/'): client
        for client in IndexerClients.get_all_clients()
        if client.get_indexer_data()['url'].startswith(url + '/')
    }

    for indexer_url, client in synced.items():
        data = client.get_indexer_data()
        if indexer_url not in wanted:
            client.delete_indexer()
            result['removed'].append(data['title'])
            continue

        _, _, title = wanted.pop(indexer_url)
        if data['title'] != title or data['api_key'] != api_key:
            try:
                client.update_indexer({
                    'title': title,
                    'enabled': data['enabled'],
                    'url': data['url'],
                    'api_key': api_key,
                    'categories': data['categories']
                })
                result['updated'].append(title)
            except (ClientNotWorking, CredentialInvalid) as e:
                result['failed'].append(f'{title}: {_reason(e)}')

    for indexer_url, (download_type, client_type, title) in wanted.items():
        try:
            IndexerClients.add(
                download_type, client_type, True, title, indexer_url,
                api_key=api_key, categories=None
            )
            result['added'].append(title)
        except (ClientNotWorking, CredentialInvalid) as e:
            result['failed'].append(f'{title}: {_reason(e)}')

    LOGGER.info('Synced indexers from Prowlarr: %s', result)
    return result
