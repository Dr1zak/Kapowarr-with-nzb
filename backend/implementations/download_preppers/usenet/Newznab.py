# -*- coding: utf-8 -*-

from re import IGNORECASE, compile
from typing import List, Type, Union
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from xml.etree.ElementTree import ParseError, fromstring

from requests import RequestException

from backend.base.custom_exceptions import (DownloadLinkBroken,
                                            EnqueuingDownloadFailure,
                                            ExternalClientNotFound,
                                            IssueNotFound)
from backend.base.definitions import (Download, DownloadPrepper,
                                      DownloadService, DownloadType,
                                      EnqueuingDownloadFailureReason)
from backend.base.file_extraction import (extract_filename_data,
                                          refine_special_version)
from backend.base.helpers import Session
from backend.base.logging import LOGGER
from backend.implementations.download_clients.Usenet import UsenetDownload
from backend.implementations.download_prepper_manager import DownloadPreppers
from backend.implementations.indexer_client_manager import IndexerClients
from backend.implementations.indexer_clients.usenet.Newznab import (
    RELEASE_TITLES, _clean_release_title)
from backend.implementations.matching import download_group_filter
from backend.implementations.volumes import Volume

content_disposition_filename = compile(
    r'filename\*?=(?:UTF-8\'\')?"?([^";]+?)(?:\.nzb)?"?(?:;|$)',
    IGNORECASE
)


def strip_api_key(link: str) -> str:
    """Remove the API key from an NZB link ('apikey', or 'r' in feed links).

    Args:
        link (str): The NZB link.

    Returns:
        str: The link without the API key.
    """
    parts = urlsplit(link)
    query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if k.lower() not in ('apikey', 'r')
    ]
    return urlunsplit(parts._replace(query=urlencode(query)))


@DownloadPreppers.register_prepper(DownloadType.USENET, "Newznab")
class NewznabPrepper(DownloadPrepper):
    download_class: Type[UsenetDownload] = UsenetDownload
    download_service = DownloadService.USENET

    @property
    def web_title(self) -> Union[str, None]:
        return self._web_title

    def __init__(
        self,
        link: str,
        indexer_id: int,
        volume_id: int,
        issue_id: Union[int, None] = None,
        force_match: bool = False
    ) -> None:
        self.link = link
        self.indexer_id = indexer_id
        self.volume_id = volume_id
        self.issue_id = issue_id
        self.force_match = force_match
        self._web_title: Union[str, None] = None
        return

    def _fetch_release_title(self) -> str:
        """Get the release title by fetching the NZB file. Only used when the
        title isn't known from a recent search (e.g. Kapowarr restarted in
        between searching and downloading).

        Raises:
            EnqueuingDownloadFailure: The NZB couldn't be fetched.

        Returns:
            str: The release title.
        """
        LOGGER.debug(f"Fetching NZB to determine release title: {self.link}")
        try:
            with Session() as session:
                response = session.get(self.link)
            if not response.ok:
                raise RequestException

        except RequestException:
            raise EnqueuingDownloadFailure(
                EnqueuingDownloadFailureReason.LINK_BROKEN
            )

        result = content_disposition_filename.search(
            response.headers.get('Content-Disposition', '')
        )
        if result:
            return result.group(1)

        try:
            root = fromstring(response.content)
            for el in root.iter():
                if (
                    el.tag.rsplit('}', 1)[-1] == 'meta'
                    and el.get('type') in ('name', 'title')
                    and el.text
                ):
                    return el.text.strip()

        except ParseError:
            raise EnqueuingDownloadFailure(
                EnqueuingDownloadFailureReason.LINK_BROKEN
            )

        raise EnqueuingDownloadFailure(
            EnqueuingDownloadFailureReason.LINK_BROKEN
        )

    def get_downloads(self) -> List[Download]:
        if self.link in RELEASE_TITLES:
            title = RELEASE_TITLES[self.link]
        else:
            title = _clean_release_title(self._fetch_release_title())
        self._web_title = title

        volume = Volume(self.volume_id)
        volume_data = volume.get_data()
        info = extract_filename_data(
            title,
            assume_volume_number=False,
            fix_year=True
        )

        if not self.force_match and not download_group_filter(
            info,
            volume_data,
            volume.get_ending_year(),
            volume.get_issues()
        ):
            raise EnqueuingDownloadFailure(
                EnqueuingDownloadFailureReason.NO_MATCHES
            )

        info = refine_special_version(volume_data, info)

        indexer_title = IndexerClients.get_client(self.indexer_id).title

        try:
            download = self.download_class(
                download_link=self.link,
                volume_id=self.volume_id,
                covered_issues=info["issue_number"],
                download_service=self.download_service,
                source_name=indexer_title,
                # Shown in the history; don't store the API key there
                web_link=strip_api_key(self.link),
                web_title=title,
                web_sub_title=None,
                forced_match=self.force_match
            )

        except ExternalClientNotFound:
            raise EnqueuingDownloadFailure(
                EnqueuingDownloadFailureReason.NO_DOWNLOAD_CLIENT
            )

        except IssueNotFound:
            raise EnqueuingDownloadFailure(
                EnqueuingDownloadFailureReason.NO_MATCHES
            )

        except DownloadLinkBroken:
            raise EnqueuingDownloadFailure(
                EnqueuingDownloadFailureReason.LINK_BROKEN
            )

        return [download]
