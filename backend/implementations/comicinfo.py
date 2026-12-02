# -*- coding: utf-8 -*-

"""
Writing ComicInfo.xml (the metadata format used by Komga, Kavita and most
comic readers) into CBZ files, with the data from ComicVine.
"""

from os import remove, replace
from os.path import getsize
from typing import Collection, List, Union
from xml.etree.ElementTree import Element, SubElement, tostring
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, is_zipfile

from backend.base.definitions import IssueData, VolumeData
from backend.base.logging import LOGGER
from backend.internals.db import get_db

COMICINFO_NAME = "ComicInfo.xml"


def build_comicinfo(volume: VolumeData, issue: IssueData) -> bytes:
    """Create the ComicInfo.xml content for an issue.

    Args:
        volume (VolumeData): The volume of the issue.
        issue (IssueData): The issue.

    Returns:
        bytes: The XML.
    """
    root = Element('ComicInfo')

    def add(tag: str, value: Union[str, int, None]) -> None:
        if value not in (None, ''):
            SubElement(root, tag).text = str(value)

    add('Title', issue.title)
    add('Series', volume.title)
    add('Number', issue.issue_number)
    # Like ComicTagger: the start year identifies the volume of a series
    add('Volume', volume.year or volume.volume_number)
    add('Summary', issue.description)
    if issue.date:
        year, month, day = (issue.date.split('-') + ['', ''])[:3]
        add('Year', int(year))
        if month:
            add('Month', int(month))
        if day:
            add('Day', int(day))
    add('Publisher', volume.publisher)
    add('Web', f'https://comicvine.gamespot.com/issue/4000-{issue.comicvine_id}/')
    # The [CVDB...] tag is how other tools recognise the ComicVine ID
    add('Notes', f'Tagged by Kapowarr with ComicVine data [CVDB{issue.comicvine_id}]')

    return tostring(root, encoding='utf-8', xml_declaration=True)


def write_comicinfo(filepath: str, xml: bytes) -> bool:
    """Put ComicInfo.xml in a CBZ file, replacing an existing one.

    Args:
        filepath (str): The CBZ file.
        xml (bytes): The ComicInfo.xml content.

    Returns:
        bool: Whether it was written (False if the file is not a zip).
    """
    if not is_zipfile(filepath):
        return False

    with ZipFile(filepath) as archive:
        existing = [
            n for n in archive.namelist()
            if n.lower() == COMICINFO_NAME.lower()
        ]

    if not existing:
        # Appending doesn't rewrite the pages, so it's fast
        with ZipFile(filepath, 'a') as archive:
            archive.writestr(COMICINFO_NAME, xml, compress_type=ZIP_DEFLATED)
        return True

    # A zip can't replace a file, so copy everything except the old one
    tmp = filepath + '.kapowarr-tmp'
    try:
        with ZipFile(filepath) as src, ZipFile(tmp, 'w') as dst:
            for item in src.infolist():
                if item.filename not in existing:
                    dst.writestr(item, src.read(item.filename))
            dst.writestr(COMICINFO_NAME, xml, compress_type=ZIP_DEFLATED)
        replace(tmp, filepath)

    except BaseException:
        try:
            remove(tmp)
        except OSError:
            pass
        raise

    return True


def tag_volume_files(
    volume_id: int,
    filepaths: Union[Collection[str], None] = None
) -> List[str]:
    """Write ComicInfo.xml into the CBZ files of a volume that each contain
    one issue.

    Args:
        volume_id (int): The ID of the volume.
        filepaths (Union[Collection[str], None], optional): Only these files.
            Defaults to None (all files of the volume).

    Returns:
        List[str]: The files that were written to.
    """
    from backend.implementations.volumes import Issue, Volume

    cursor = get_db()
    file_issues = cursor.execute("""
        SELECT f.filepath, MIN(if.issue_id), COUNT(*)
        FROM files f
        INNER JOIN issues_files if
        ON f.id = if.file_id
        INNER JOIN issues i
        ON if.issue_id = i.id
        WHERE i.volume_id = ?
        GROUP BY f.id;
        """,
        (volume_id,)
    ).fetchall()

    volume = Volume(volume_id).get_data()
    written: List[str] = []
    for filepath, issue_id, issue_count in file_issues:
        if (
            issue_count != 1
            # Covers multiple issues, so there's no single metadata
            or not filepath.lower().endswith('.cbz')
            or (filepaths is not None and filepath not in filepaths)
        ):
            continue

        try:
            if write_comicinfo(filepath, build_comicinfo(
                volume, Issue(issue_id).get_data()
            )):
                cursor.execute(
                    "UPDATE files SET size = ? WHERE filepath = ?;",
                    (getsize(filepath), filepath)
                )
                written.append(filepath)

        except (OSError, BadZipFile):
            LOGGER.exception('Writing ComicInfo.xml to %s failed: ', filepath)

    return written
