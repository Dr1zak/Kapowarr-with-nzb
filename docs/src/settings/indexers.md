This settings page allows you to manage your download indexers. Aside from the standard options, there are options that are specific to certain types of indexers. These are listed below.

## GetComics

### Avoid Large Downloads

GetComics offers downloads directly from their servers, but throttles the download speed significantly after downloading the first 400MB of a file. If the file is smaller than 400MB, then the download speed is never throttled. When this option is enabled, then if a file is larger than 400MB, try all external services (like Mega, MediaFire, etc.) first before resorting to downloading directly from the servers of GetComics.

### Service Preference

GetComics not only offers downloads directly from their servers, but also via services like Mega and MediaFire. When a download on GetComics is found and has multiple possible download services, this defines which service takes priority. If the first download fails, Kapowarr will try the next service in order.

If you have an account for one of these services (see [Credentials](./downloadclients.md#credentials) setting), you might want to put that one at the top, to make Kapowarr take advantage of the extra features that the account offers (extra bandwidth, higher rate limit, etc.).  

## Newznab (Usenet)

Kapowarr can search usenet indexers that offer a Newznab API. This includes most usenet indexers (NZBGeek, DrunkenSlug, etc.) and indexer managers like NZBHydra2 and Prowlarr. Multiple Newznab indexers can be added. Downloads found on a Newznab indexer are sent to a [usenet client](./downloadclients.md#usenet-clients), so at least one needs to be added.

### URL

The base URL of the indexer's API, e.g. `https://api.nzbgeek.info` for NZBGeek or `http://192.168.2.15:5076` for NZBHydra2. Kapowarr adds `/api` itself if it's not included already. Use the API URL that the indexer shows on its API page, which is not always the same as the URL of its website. For Prowlarr, use the per-indexer Newznab URL (e.g. `http://192.168.2.15:9696/1/`) and the Prowlarr API key.

### API Key

The API key of your account at the indexer (or the API key of NZBHydra2/Prowlarr).

### Categories

The Newznab categories to search in, separated by commas. Leave empty to detect them automatically: Kapowarr asks the indexer which categories it has, and uses every category with "comic" in its name (falls back to the standard comics category, `7030`). Fill this in only to override that, e.g. `7030,7020` to also search ebooks. Releases that are not in one of these categories will not be found.

Kapowarr also uses the maximum page size that the indexer reports, so that no results are skipped on indexers that return fewer than 100 results per page.

### API limits

Most usenet indexers limit how many API calls (searches and NZB downloads) can be made per day. To use as few as possible, Kapowarr searches for a volume as a whole first. If more than 5 issues are still missing afterwards, it does not search for them one by one.

The RSS sync (checking for new releases) runs every 30 minutes and costs 1 to 5 API calls per indexer each time, so at least 48 calls per day. If your indexer allows fewer calls per day (common on free accounts), make the RSS sync run less often under System > Tasks > Scheduled, e.g. every 4 hours.

### Problems

When searching on an indexer fails (e.g. the API key is wrong, the API limit is reached or the indexer is down), the indexer is marked with ⚠ on this page. Open it to see what went wrong. The mark disappears once a search succeeds again.
