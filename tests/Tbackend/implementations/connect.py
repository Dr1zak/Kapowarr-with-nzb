import unittest
from os.path import join
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch
from xml.etree.ElementTree import fromstring
from zipfile import ZipFile

from backend.base.definitions import IssueData, SpecialVersion, VolumeData
from backend.implementations import connect
from backend.implementations.comicinfo import build_comicinfo, write_comicinfo


def _volume() -> VolumeData:
    return VolumeData(
        id=1, comicvine_id=5, title='Batman', alt_title=None, year=2016,
        volume_number=3, description='', site_url='', publisher='DC Comics',
        monitored=True, monitor_new_issues=True, root_folder=1, folder='/x',
        custom_folder=False, special_version=SpecialVersion.NORMAL,
        special_version_locked=False, last_cv_fetch=0
    )


def _issue() -> IssueData:
    return IssueData(
        id=1, volume_id=1, comicvine_id=123, issue_number='1',
        calculated_issue_number=1.0, title='I Am Gotham <Part 1>',
        date='2016-06-15', description='Summary & more', monitored=True,
        files=[]
    )


class ComicInfo(unittest.TestCase):
    def test_build(self):
        root = fromstring(build_comicinfo(_volume(), _issue()))
        get = lambda tag: root.findtext(tag)
        self.assertEqual(get('Series'), 'Batman')
        self.assertEqual(get('Number'), '1')
        self.assertEqual(get('Title'), 'I Am Gotham <Part 1>')
        self.assertEqual(get('Volume'), '2016')
        self.assertEqual(
            (get('Year'), get('Month'), get('Day')), ('2016', '6', '15')
        )
        self.assertEqual(get('Publisher'), 'DC Comics')
        self.assertIn('[CVDB123]', get('Notes'))

    def test_write(self):
        with TemporaryDirectory() as tmp:
            cbz = join(tmp, 'a.cbz')
            with ZipFile(cbz, 'w') as z:
                z.writestr('001.jpg', b'page')

            # Added to an archive without one
            self.assertTrue(write_comicinfo(cbz, b'<ComicInfo>1</ComicInfo>'))
            # Replaces an existing one
            self.assertTrue(write_comicinfo(cbz, b'<ComicInfo>2</ComicInfo>'))
            with ZipFile(cbz) as z:
                self.assertEqual(sorted(z.namelist()), ['001.jpg', 'ComicInfo.xml'])
                self.assertEqual(z.read('ComicInfo.xml'), b'<ComicInfo>2</ComicInfo>')
                self.assertEqual(z.read('001.jpg'), b'page')

            # Not a zip (e.g. a RAR with the wrong extension)
            fake = join(tmp, 'b.cbz')
            with open(fake, 'wb') as f:
                f.write(b'Rar!\x1a\x07\x00')
            self.assertFalse(write_comicinfo(fake, b'<ComicInfo/>'))


class Webhooks(unittest.TestCase):
    def _body(self, url: str) -> dict:
        with patch.object(connect.requests, 'post') as post:
            connect._send_webhook(url, 'imported', 'Imported: Batman 001')
        return post.call_args.kwargs['json']

    def test_discord(self):
        self.assertEqual(
            self._body('https://discord.com/api/webhooks/1/abc'),
            {'content': 'Imported: Batman 001'}
        )

    def test_generic(self):
        self.assertEqual(
            self._body('https://ntfy.example/hook'),
            {'event': 'imported', 'message': 'Imported: Batman 001',
                'text': 'Imported: Batman 001'}
        )

    def test_failure_is_logged_not_raised(self):
        with patch.object(
            connect.requests, 'post',
            side_effect=connect.requests.ConnectionError
        ):
            connect._send_webhook('https://x', 'grabbed', 'x')


class MediaServers(unittest.TestCase):
    def test_komga_scans_every_library(self):
        libraries = MagicMock()
        libraries.json.return_value = [{'id': 'A'}, {'id': 'B'}]
        with patch.object(connect.requests, 'get', return_value=libraries), \
                patch.object(connect.requests, 'post') as post:
            connect.scan_media_server_now('komga', 'http://k', 'key')
        self.assertEqual(
            [c.args[0] for c in post.call_args_list],
            ['http://k/api/v1/libraries/A/scan',
                'http://k/api/v1/libraries/B/scan']
        )
        self.assertEqual(post.call_args.kwargs['headers'], {'X-API-Key': 'key'})

    def test_kavita(self):
        with patch.object(connect.requests, 'post') as post:
            connect.scan_media_server_now('kavita', 'http://k', 'key')
        self.assertEqual(post.call_args.args[0], 'http://k/api/Library/scan-all')
        self.assertEqual(post.call_args.kwargs['headers'], {'X-API-Key': 'key'})
