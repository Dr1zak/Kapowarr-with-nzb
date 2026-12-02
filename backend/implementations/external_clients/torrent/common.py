# -*- coding: utf-8 -*-

"""
Functionality shared by the torrent clients, for torrents that come from an
indexer (a link to a .torrent file, or a magnet link).
"""

from base64 import b32decode
from hashlib import sha1
from typing import Tuple, Union
from urllib.parse import parse_qs, urljoin, urlsplit

from bencoding import bdecode, bencode
from requests.exceptions import RequestException

from backend.base.custom_exceptions import DownloadLinkBroken
from backend.base.helpers import Session

MAX_REDIRECTS = 5


def magnet_info(magnet: str) -> Tuple[str, str]:
    """Get the info hash and name of a magnet link.

    Args:
        magnet (str): The magnet link.

    Raises:
        DownloadLinkBroken: Not a valid magnet link.

    Returns:
        Tuple[str, str]: The info hash (lowercase hex) and the name ('' if
            unknown).
    """
    query = parse_qs(urlsplit(magnet).query)
    for xt in query.get('xt', []):
        if xt.lower().startswith('urn:btih:'):
            t_hash = xt[9:]
            if len(t_hash) == 32:
                # Base32 form
                t_hash = b32decode(t_hash.upper()).hex()
            return t_hash.lower(), query.get('dn', [''])[0]
    raise DownloadLinkBroken(magnet)


def fetch_torrent(link: str) -> Tuple[Union[str, bytes], str, str]:
    """Get the torrent behind a link. Indexers (and Prowlarr/Jackett) either
    supply a .torrent file or redirect to a magnet link.

    Args:
        link (str): A magnet link or a link to a .torrent file.

    Raises:
        DownloadLinkBroken: The link doesn't lead to a torrent.

    Returns:
        Tuple[Union[str, bytes], str, str]: The magnet link or the contents
            of the .torrent file, the info hash (lowercase hex) and the name
            of the torrent.
    """
    try:
        with Session() as session:
            for _ in range(MAX_REDIRECTS):
                if link.startswith('magnet:'):
                    return (link, *magnet_info(link))

                response = session.get(link, allow_redirects=False)
                if response.is_redirect:
                    link = urljoin(link, response.headers['Location'])
                    continue
                break

    except RequestException:
        raise DownloadLinkBroken(link)

    if not response.ok:
        raise DownloadLinkBroken(link)

    try:
        info = bdecode(response.content)[b'info']
        return (
            response.content,
            sha1(bencode(info)).hexdigest(),
            info[b'name'].decode(errors='replace')
        )
    except Exception:
        # Not a torrent file
        raise DownloadLinkBroken(link)
