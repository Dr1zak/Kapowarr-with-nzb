import unittest
from typing import Dict
from unittest.mock import AsyncMock, patch

from backend.base.definitions import FilenameData
from backend.base.file_extraction import extract_filename_data
from backend.features import library_import
from backend.features.library_import import create_groups


class CreateGroupsTests(unittest.TestCase):
    def test_groups_ignore_year_for_same_volume(self):
        files: Dict[str, FilenameData] = {
            'Iron Man Volume 1 Issue 2': extract_filename_data(
                'Iron Man Volume 1 Issue 2'
            ),
            'Iron Man Volume 1 Issue 3': extract_filename_data(
                'Iron Man Volume 1 Issue 3'
            )
        }

        groups = create_groups(files)

        self.assertEqual(len(groups), 1)
        self.assertEqual(set(groups[1].keys()), set(files.keys()))

    def test_groups_detect_volume_as_issue_matches(self):
        files: Dict[str, FilenameData] = {
            'Iron Man Volume 1 Issue 2': extract_filename_data(
                'Iron Man Volume 1 Issue 2'
            ),
            'Iron Man Volume 1 Issue 3': extract_filename_data(
                'Iron Man Volume 1 Issue 3'
            ),
            'Iron Man Volume 2': extract_filename_data(
                'Iron Man Volume 2'
            ),
            'Iron Man Volume 3': extract_filename_data(
                'Iron Man Volume 3'
            )
        }

        groups = create_groups(files)

        self.assertEqual(len(groups), 2)
        self.assertEqual(set(groups[1].keys()), {
            "Iron Man Volume 1 Issue 2",
            "Iron Man Volume 1 Issue 3"
        })
        self.assertEqual(set(groups[2].keys()), {
            "Iron Man Volume 2",
            "Iron Man Volume 3"
        })

    def test_groups_require_sequential_years_and_issue_numbers(self):
        files: Dict[str, FilenameData] = {
            'Iron Man Volume 1 Issue 2 (2025)': extract_filename_data(
                'Iron Man Volume 1 Issue 2 (2025)'
            ),
            'Iron Man Volume 1 Issue 3 (2026)': extract_filename_data(
                'Iron Man Volume 1 Issue 3 (2026)'
            ),
            'Iron Man Volume 1 Issue 5 (2026)': extract_filename_data(
                'Iron Man Volume 1 Issue 5 (2026)'
            )
        }

        groups = create_groups(files)
        self.assertEqual(len(groups), 1)
        self.assertEqual(set(groups[1].keys()), set(files.keys()))


class PrefetchVolumesTests(unittest.TestCase):
    def test_incomplete_volumes_are_left_out(self):
        # Volume 2 misses an issue (e.g. rate limit during fetching), so it
        # must be fetched separately instead of being added with one issue
        volumes = [
            {'comicvine_id': 1, 'issue_count': 2, 'issues': None},
            {'comicvine_id': 2, 'issue_count': 2, 'issues': None}
        ]
        issues = [
            {'comicvine_id': 11, 'volume_id': 1},
            {'comicvine_id': 12, 'volume_id': 1},
            {'comicvine_id': 21, 'volume_id': 2}
        ]
        with patch.object(library_import, 'ComicVine') as CV:
            CV.return_value.fetch_volumes = AsyncMock(return_value=volumes)
            CV.return_value.fetch_issues = AsyncMock(return_value=issues)
            result = library_import._prefetch_volumes([1, 2])

        self.assertEqual(list(result), [1])
        self.assertEqual(len(result[1]['issues'] or []), 2)

    def test_nothing_to_fetch(self):
        with patch.object(library_import, 'ComicVine') as CV:
            self.assertEqual(library_import._prefetch_volumes([]), {})
            CV.assert_not_called()
