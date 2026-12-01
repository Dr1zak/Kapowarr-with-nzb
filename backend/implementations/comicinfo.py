# -*- coding: utf-8 -*-

"""
Writing ComicInfo.xml (the metadata format used by Komga, Kavita and most
comic readers) into CBZ files, with the data from ComicVine.
"""

from os import remove, replace
from typing import Union
from xml.etree.ElementTree import Element, SubElement, tostring
from zipfile import ZIP_DEFLATED, ZipFile, is_zipfile

from backend.base.definitions import IssueData, VolumeData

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
