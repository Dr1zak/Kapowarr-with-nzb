# Changelog

All notable changes of this fork (Kapowarr with usenet support) compared to
upstream Kapowarr v1.3.2.

## Unreleased

### Added

- **Usenet support.**
    - **Newznab indexers** (Settings > Indexers > Usenet): works with most usenet indexers (NZBGeek, DrunkenSlug, etc.) and with NZBHydra2 and Prowlarr. Multiple indexers can be added.
    - **NZBGet** (v18+) and **SABnzbd** (v3+) as download clients (Settings > Download Clients > Usenet Clients).
    - Kapowarr downloads the NZB file itself and sends it to the client, so the client doesn't need access to the indexer. Finished downloads are imported, renamed and matched like torrents.
    - Issues are searched both as `001` and `1`, as most usenet releases use zero-padded issue numbers.
    - After a restart, Kapowarr picks up downloads that are already in the client instead of grabbing them again.
- **Automatic indexer setup**: Kapowarr asks each Newznab indexer for its capabilities, and uses its comics categories (also custom ones) and its page size. Works with any Newznab indexer, e.g. NZBGeek (`https://api.nzbgeek.info`), DrunkenSlug, NZBHydra2 and Prowlarr.
- **Newznab categories**: optionally override which categories to search per indexer.
- **Download client category and priority** for NZBGet and SABnzbd (default category: `kapowarr`).
- **Indexer problems are shown** on the Indexers page: an indexer whose last search failed is marked with ⚠ and the reason (wrong API key, API limit reached, connection failed). The mark disappears when a search succeeds again.
- **Torrent indexers** (Torznab): search torrent indexers (directly, or through Prowlarr or Jackett) and download with qBittorrent or Transmission. The `.torrent` file is uploaded to the client, so private trackers work. Releases without seeders are skipped.
- **Prowlarr sync** (Settings > Indexers > Prowlarr): add all Prowlarr indexers that have comics (usenet and torrent) in one go, and keep them in sync every 6 hours.
- **Concurrent usenet/torrent downloads** setting (Settings > Download): how many usenet/torrent downloads are sent to the download client at once. The rest waits in the queue of Kapowarr. `0` means unlimited (the default, and the previous behaviour).
- **Concurrent direct downloads** can now be set to `0` for unlimited.
- **Unraid template** (`unraid/kapowarr-with-nzb.xml`), running as `99:100` with a single `/data` folder for comics and downloads so that imports are instant moves.
- **Docker image build**: a GitHub Actions workflow publishes the image to `ghcr.io/dr1zak/kapowarr-with-nzb` on every push to `main` and for version tags.
- A clear error when downloading a usenet release while no usenet client is set up.
- **Wanted page** (Volumes > Wanted): all monitored issues that are released but missing, with 'Search Selected' and 'Search All'. The Volumes page also has a 'Search All Missing' button.
- **More sorting and filtering**: the Volumes page can be sorted on most missing issues and size on disk, and filtered on unmonitored, complete and volumes without files. The Wanted page can be sorted on date or volume title and filtered on volume title.
- **Calendar** (Volumes > Calendar): the issues of monitored volumes per release date, per month, with their status.
- **Weekly pull list** (Volumes > Pull List): the comics released this week (or any other week) according to ComicVine, which of them you follow, and one click to add a new series. Filter on #1 issues to find new series.
- **Release preferences** (Settings > Download): minimum/maximum size, rejected words (e.g. `password`) and preferred words (e.g. `digital`) for picking releases.
- **Health warnings**: indexers that fail and download clients that can't be reached are shown on System > Status.
- **ComicInfo.xml** (Settings > Metadata): write the ComicVine data into downloaded CBZ files, so Komga, Kavita and comic readers show the right series, number, title, date, summary and publisher.
- **Write Metadata for existing comics**: a button on the volume page and a Mass Edit action write ComicInfo.xml into the CBZ files you already have.
- **Search buttons** on History (failed downloads), Calendar (missing issues) and Pull List (issues not yet downloaded).
- **Issue covers** in the issue list of a volume, loaded from ComicVine only when visible.
- **Komga/Kavita scan** (Settings > General > Connect): ask the comic server to scan after an import, so new comics show up right away.
- **Notifications** (Settings > General > Connect): a Discord or other webhook message when a download is grabbed, imported or failed, and when a problem appears on System > Status.
- **Failed downloads are replaced automatically**: when a usenet or torrent download fails, the release is blocklisted and Kapowarr searches for another release right away, instead of waiting for the next RSS sync.

### Changed

- **Fewer indexer API calls**: usenet indexers don't search for issues one by one when more than 5 issues are still missing after the volume search. A volume search typically costs 2 API calls instead of over 10.
- **RSS sync on Newznab fetches more pages when needed**, so releases are no longer missed when more than 100 are posted between two syncs. A quiet sync still costs one API call.
- **Volume covers are only re-downloaded** when the issues of the volume changed or every 30 days, instead of every cover every day. A failed cover download no longer removes the existing cover.
- NZBGet's download history is only fetched once a download has left NZBGet's queue, instead of every 30 seconds.
- RSS sync matches releases to volumes much faster (about 3 seconds to 0.02 seconds for 2,000 volumes and 300 releases).
- The library list is loaded with one query for all volumes instead of separate counts per volume.
- Database writes no longer wait for the disk on every commit (`synchronous = NORMAL`, safe with the write-ahead log), and there's a new index on `volume_files.volume_id`.
- Direct downloads send at most two progress updates per second, and the shown speed is averaged over that time.
- The Docker image is only built and published when the tests pass.
- **Library import is much lighter on ComicVine**: the data of all new volumes is fetched in bulk, instead of three API calls per volume. Importing 30 volumes takes 3 API calls instead of 60, so large imports no longer stop halfway at the ComicVine rate limit. If the limit is reached anyway, the log says how many volumes weren't imported.
- **Library import runs in the background** as a task with progress, instead of inside one web request that could time out behind a reverse proxy.
- Library import doesn't scan the folder of a new volume twice, and doesn't run the database clean-up for every volume.
- The library import proposal stops reading the root folders once the folder limit is reached (about 7x faster on a library of 50,000 files).

### Fixed

- **Only the first indexer was used for searching** when more than one indexer was set up; the others were skipped.
- **Searching crashed** when two indexers finished searching in the same round.
- **Downloads could get stuck in the queue**: when multiple downloads of the same download client (qBittorrent, Transmission, NZBGet, SABnzbd) were active, updating their status could crash a download thread.
- A download could be started twice when multiple downloads finished at the same moment.
- The test button when adding an indexer showed an error message even when the test succeeded.
- Results were skipped on indexers that return fewer than 100 results per page.
- Transmission: a torrent that was removed in Transmission made the status updates crash.
- A torrent of a single file couldn't be imported.
- **SABnzbd downloads were never imported** when the category set in Kapowarr (default `kapowarr`) didn't exist in SABnzbd.
- **Usenet/torrent downloads got stuck** when the download client was unreachable for a moment (e.g. while its container updates). Kapowarr now retries, and a stuck download no longer blocks the queue.
- **Downloads were reported as successful while nothing was imported** when Kapowarr can't access the folder of the download client (e.g. different Docker mounts). They are now marked as failed with a clear error in the log, and are left in the client.
- A warning is logged when a download disappears from the usenet client, e.g. because the client doesn't keep its history.
- The indexer API key is no longer stored in the download history.
- The Unraid template no longer overrides the time zone of the server, and keeps the logs in appdata.
- **'Import and Rename' crashed** on files with an apostrophe in the name (e.g. `Marvel's Voices`) when 'Change file date' is enabled. The remaining volumes were then not imported.
- Files imported through library import didn't get their file date set when 'Create empty volume folders' is disabled or when the files were moved into an existing volume.

### Upgrade notes

- The database is migrated automatically on startup (to version 55).
- Issue covers of volumes that were added before appear after the next full refresh: click 'Update All' on the Volumes page once.
- On Unraid, map the same host folder to `/data` in Kapowarr and in your download client (NZBGet, SABnzbd, qBittorrent), and add `/data/comics` as root folder in Kapowarr. See the Docker installation docs.
- For NZBGet, keep the `AppendNzbDir` option enabled (the default). Kapowarr only imports from a folder that belongs to a single download.
- After the first image build, set the package on GitHub (`kapowarr-with-nzb` under Packages) to public, so Unraid can pull it without logging in.
