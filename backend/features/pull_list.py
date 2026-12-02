# -*- coding: utf-8 -*-

"""
The weekly pull list: the comics released in a week, according to ComicVine,
and whether their volume is in the library.
"""

from asyncio import run
from datetime import date, timedelta
from time import time
from typing import Any, Dict, List, Tuple

from backend.implementations.comicvine import ComicVine
from backend.internals.db import get_db

CACHE_TIME = 6 * 60 * 60
"Seconds to remember the releases of a week, to save ComicVine API calls"

CACHE_SIZE = 8
"The amount of weeks to remember"

_cache: Dict[date, Tuple[float, List[Dict[str, Any]]]] = {}


def get_pull_list(day: date) -> Dict[str, Any]:
    """Get the comics released in the week (Monday to Sunday) of a day.

    Args:
        day (date): A day in the week.

    Raises:
        MetadataSourceRateLimitReached: The ComicVine rate limit is reached.
        InvalidKeyValue: The ComicVine API key is not valid.

    Returns:
        Dict[str, Any]: The first and last day of the week, and the releases.
            Each release has `volume_id`: the ID of its volume in the
            library, or `None`.
    """
    start = day - timedelta(days=day.weekday())
    end = start + timedelta(days=6)

    cached = _cache.get(start)
    if cached is None or cached[0] + CACHE_TIME < time():
        releases = run(ComicVine().fetch_releases(
            start.isoformat(), end.isoformat()
        ))
        _cache[start] = (time(), releases)
        while len(_cache) > CACHE_SIZE:
            del _cache[min(_cache, key=lambda k: _cache[k][0])]
    else:
        releases = cached[1]

    cv_ids = {r['volume_cv_id'] for r in releases}
    cv_to_id: Dict[int, int] = dict(get_db().execute(
        f"""
        SELECT comicvine_id, id
        FROM volumes
        WHERE comicvine_id IN ({','.join('?' * len(cv_ids))});
        """,
        tuple(cv_ids)
    )) if cv_ids else {}

    # Issues of library volumes: whether they're downloaded
    issue_cv_ids = tuple(
        r['comicvine_id'] for r in releases if r['volume_cv_id'] in cv_to_id
    )
    cv_to_issue: Dict[int, Tuple[int, bool]] = {
        cv_id: (issue_id, bool(downloaded))
        for cv_id, issue_id, downloaded in get_db().execute(
            f"""
            SELECT
                i.comicvine_id, i.id,
                EXISTS (
                    SELECT 1 FROM issues_files f WHERE f.issue_id = i.id
                )
            FROM issues i
            WHERE i.comicvine_id IN ({','.join('?' * len(issue_cv_ids))});
            """,
            issue_cv_ids
        )
    } if issue_cv_ids else {}

    return {
        'start': start.isoformat(),
        'end': end.isoformat(),
        'releases': sorted(
            (
                {
                    **r,
                    'volume_id': cv_to_id.get(r['volume_cv_id']),
                    'issue_id': (
                        cv_to_issue[r['comicvine_id']][0]
                        if r['comicvine_id'] in cv_to_issue else None
                    ),
                    'downloaded': (
                        r['comicvine_id'] in cv_to_issue
                        and cv_to_issue[r['comicvine_id']][1]
                    )
                }
                for r in releases
            ),
            # Length first, so that issue 2 comes before issue 10
            key=lambda r: (
                r['volume_title'].lower(),
                len(r['issue_number']),
                r['issue_number']
            )
        )
    }
