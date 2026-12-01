import unittest
from sys import getswitchinterval, setswitchinterval
from threading import Event, Thread
from typing import Any, List
from unittest.mock import MagicMock, patch

from backend.base.custom_exceptions import ClientNotWorking
from backend.base.definitions import (BrokenClientReason, Constants, Download,
                                      DownloadState, DownloadType,
                                      ExternalDownload)
from backend.features import download_queue
from backend.features.download_queue import DownloadHandler


def _handler(max_direct: int, max_external: int) -> Any:
    "A download handler without database, with the given limits"
    handler = object.__new__(DownloadHandler)
    handler.queue = []
    handler.settings = MagicMock()
    handler.settings.sv.concurrent_direct_downloads = max_direct
    handler.settings.sv.concurrent_external_downloads = max_external
    return handler


def _download(external: bool, release: Event) -> Any:
    "A queued download whose thread runs until `release` is set"
    download = MagicMock(spec=ExternalDownload if external else Download)
    download.state = DownloadState.QUEUED_STATE
    download.download_thread = Thread(target=release.wait, daemon=True)
    return download


def _started(downloads: List[Any]) -> int:
    return sum(d.download_thread.ident is not None for d in downloads)


class ConcurrentDownloads(unittest.TestCase):
    def setUp(self):
        self.release = Event()

    def tearDown(self):
        self.release.set()

    def test_external_limit(self):
        handler = _handler(max_direct=1, max_external=2)
        downloads = [_download(True, self.release) for _ in range(5)]
        handler.queue.extend(downloads)

        handler._process_queue()
        self.assertEqual(_started(downloads), 2)

        # Calling again doesn't start more
        handler._process_queue()
        self.assertEqual(_started(downloads), 2)

        # One finished and left the queue -> the next one starts
        handler.queue.remove(downloads[0])
        handler._process_queue()
        self.assertEqual(_started(downloads), 3)
        self.assertIsNotNone(downloads[2].download_thread.ident)

    def test_unlimited(self):
        handler = _handler(max_direct=0, max_external=0)
        downloads = (
            [_download(True, self.release) for _ in range(5)]
            + [_download(False, self.release) for _ in range(5)]
        )
        handler.queue.extend(downloads)
        handler._process_queue()
        self.assertEqual(_started(downloads), 10)

    def test_limits_are_separate(self):
        handler = _handler(max_direct=1, max_external=1)
        direct = [_download(False, self.release) for _ in range(3)]
        external = [_download(True, self.release) for _ in range(3)]
        handler.queue.extend(direct + external)
        handler._process_queue()
        self.assertEqual(_started(direct), 1)
        self.assertEqual(_started(external), 1)

    def test_direct_download_post_processing_frees_slot(self):
        handler = _handler(max_direct=1, max_external=0)
        downloads = [_download(False, self.release) for _ in range(2)]
        handler.queue.extend(downloads)
        handler._process_queue()
        self.assertEqual(_started(downloads), 1)

        # While importing, the next download may already start
        downloads[0].state = DownloadState.IMPORTING_STATE
        handler._process_queue()
        self.assertEqual(_started(downloads), 2)

    def test_many_threads_at_once(self):
        # Download threads call this when they finish. A download must never
        # be started twice (that raises RuntimeError in its caller).
        handler = _handler(max_direct=3, max_external=3)
        downloads = (
            [_download(True, self.release) for _ in range(150)]
            + [_download(False, self.release) for _ in range(150)]
        )
        handler.queue.extend(downloads)

        errors: List[BaseException] = []

        def process() -> None:
            try:
                for _ in range(50):
                    handler._process_queue()
            except BaseException as e:
                errors.append(e)

        # Switch between threads very often, to make a race likely
        old_interval = getswitchinterval()
        setswitchinterval(1e-6)
        try:
            for _ in range(20):
                callers = [Thread(target=process) for _ in range(8)]
                for t in callers:
                    t.start()
                for t in callers:
                    t.join()
                # Free all slots, so the next round starts new downloads
                for d in downloads:
                    if d.download_thread.ident is not None and d in handler.queue:
                        handler.queue.remove(d)
        finally:
            setswitchinterval(old_interval)

        self.assertEqual(errors, [])


class ExternalDownloadLoop(unittest.TestCase):
    "The thread that follows a usenet/torrent download in the client"

    def _run(self, statuses: List[Any], files: List[str]) -> Any:
        handler = _handler(max_direct=1, max_external=0)
        download = MagicMock(spec=ExternalDownload)
        download.id = 1
        download.volume_id = 5
        download.issue_id = 50
        download.state = DownloadState.DOWNLOADING_STATE
        download.files = files
        download.sleep_event = Event()
        download.external_client.download_type = DownloadType.USENET

        def update_status() -> None:
            status = statuses.pop(0)
            if isinstance(status, Exception):
                raise status
            download.state = status

        download.update_status.side_effect = update_status
        handler.queue.append(download)

        with patch.object(Constants, 'EXTERNAL_CLIENT_UPDATE_INTERVAL', 0), \
                patch.object(download_queue, 'WebSocket'), \
                patch.object(download_queue, 'PostProcessor') as PP, \
                patch.object(
                    download_queue, 'PostProcessorTorrentsComplete'
                ) as PPC, \
                patch('backend.features.tasks.TaskHandler') as TH, \
                patch.object(download_queue, 'StatusHandlers') as SH:
            handler._DownloadHandler__run_external_download(download)

        self.assertNotIn(download, handler.queue)
        self.tasks = [c.args[0] for c in TH.return_value.add.call_args_list]
        self.status_reports = SH.return_value.report.call_count
        return download, PP, PPC

    def test_client_down_for_a_moment(self):
        # E.g. NZBGet restarting: keep following the download
        download, _, PPC = self._run(
            [
                ClientNotWorking(BrokenClientReason.CONNECTION_ERROR),
                DownloadState.IMPORTING_STATE
            ],
            [__file__]
        )
        PPC.return_value.success.assert_called_once()
        # Shown on System > Status
        self.assertEqual(self.status_reports, 1)

    def test_files_not_found(self):
        # Must not be removed from the client or reported as success
        download, PP, PPC = self._run(
            [DownloadState.IMPORTING_STATE], ['/does/not/exist']
        )
        PPC.return_value.success.assert_not_called()
        PP.return_value.failed.assert_called_once()
        download.remove_from_client.assert_not_called()
        self.assertEqual(download.state, DownloadState.FAILED_STATE)

    def test_failed_release_searches_again(self):
        from backend.features.tasks import AutoSearchIssue
        download, _, PPC = self._run([DownloadState.FAILED_STATE], [__file__])
        PPC.return_value.perm_failed.assert_called_once()
        self.assertEqual(len(self.tasks), 1)
        self.assertIsInstance(self.tasks[0], AutoSearchIssue)
        self.assertEqual(
            (self.tasks[0].volume_id, self.tasks[0].issue_id), (5, 50)
        )

    def test_setup_problem_does_not_search_again(self):
        # Files not found is not the fault of the release
        self._run([DownloadState.IMPORTING_STATE], ['/does/not/exist'])
        self.assertEqual(self.tasks, [])
