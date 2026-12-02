import unittest
from base64 import b32encode
from hashlib import sha1
from typing import Any
from unittest.mock import MagicMock, patch

from bencoding import bencode

from backend.base.custom_exceptions import DownloadLinkBroken
from backend.features.prowlarr import _has_comics
from backend.implementations.external_clients.torrent import common
from backend.implementations.indexer_clients.usenet.Newznab import \
    _parse_response

HASH = 'a' * 40
INFO = {b'name': b'Batman 001 (2016)', b'piece length': 16384,
        b'pieces': b'x' * 20, b'length': 100}
TORRENT = bencode({b'announce': b'http://tracker/announce', b'info': INFO})


def _response(status: int = 200, content: bytes = b'', location: str = '') -> Any:
    r = MagicMock(status_code=status, content=content, ok=status < 400)
    r.is_redirect = bool(location)
    r.headers = {'Location': location}
    return r


class FetchTorrent(unittest.TestCase):
    def _fetch(self, link: str, *responses: Any) -> Any:
        with patch.object(common, 'Session') as S:
            S.return_value.__enter__.return_value.get.side_effect = responses
            return common.fetch_torrent(link)

    def test_magnet(self):
        torrent, t_hash, name = self._fetch(
            f'magnet:?xt=urn:btih:{HASH.upper()}&dn=Batman+001'
        )
        self.assertEqual((t_hash, name), (HASH, 'Batman 001'))
        self.assertTrue(torrent.startswith('magnet:'))

    def test_magnet_base32(self):
        b32 = b32encode(bytes.fromhex(HASH)).decode()
        self.assertEqual(self._fetch(f'magnet:?xt=urn:btih:{b32}')[1], HASH)

    def test_torrent_file(self):
        torrent, t_hash, name = self._fetch(
            'http://prowlarr/1/download?link=x', _response(content=TORRENT)
        )
        self.assertEqual(torrent, TORRENT)
        self.assertEqual(t_hash, sha1(bencode(INFO)).hexdigest())
        self.assertEqual(name, 'Batman 001 (2016)')

    def test_redirect_to_magnet(self):
        # Prowlarr/Jackett redirect to the magnet link of magnet-only sites
        torrent, t_hash, _ = self._fetch(
            'http://prowlarr/1/download?link=x',
            _response(302, location=f'magnet:?xt=urn:btih:{HASH}')
        )
        self.assertEqual(t_hash, HASH)

    def test_broken(self):
        with self.assertRaises(DownloadLinkBroken):
            self._fetch('http://x/t', _response(content=b'<html>nope</html>'))
        with self.assertRaises(DownloadLinkBroken):
            self._fetch('http://x/t', _response(404))


class TorznabResponse(unittest.TestCase):
    def test_seeders_and_magnet(self):
        xml = (
            '<rss xmlns:torznab="http://torznab.com/schemas/2015/feed"><channel>'
            '<item><title>Batman 001 (2016)</title><link>http://p/1/dl</link>'
            '<torznab:attr name="seeders" value="12"/>'
            '<torznab:attr name="size" value="5000"/></item>'
            '<item><title>Batman 002 (2016)</title>'
            f'<torznab:attr name="magneturl" value="magnet:?xt=urn:btih:{HASH}"/>'
            '<torznab:attr name="seeders" value="0"/></item>'
            '</channel></rss>'
        )
        items, _, _ = _parse_response(xml)
        self.assertEqual(
            [(i['link'], i['seeders'], i['size']) for i in items],
            [('http://p/1/dl', 12, 5000), (f'magnet:?xt=urn:btih:{HASH}', 0, -1)]
        )


class ProwlarrComics(unittest.TestCase):
    def test_has_comics(self):
        books = {'id': 7000, 'name': 'Books', 'subCategories': [
            {'id': 7030, 'name': 'Books/Comics'}]}
        ebooks = {'id': 7000, 'name': 'Books', 'subCategories': [
            {'id': 7020, 'name': 'Books/EBook'}]}
        self.assertTrue(_has_comics({'capabilities': {'categories': [books]}}))
        self.assertFalse(_has_comics({'capabilities': {'categories': [ebooks]}}))
        self.assertFalse(_has_comics({}))
