## Fetching

### Date Type

The type of release date that should be fetched for issues. Either the cover date or in-store date.

## Writing

### Write ComicInfo.xml

Put the ComicVine data of the issue (series, issue number, title, release date, summary and publisher) in downloaded CBZ files as `ComicInfo.xml`. Comic servers and readers like Komga and Kavita read this file, so they show the right metadata instead of guessing from the filename. An existing `ComicInfo.xml` in the file is replaced.

This setting applies to new downloads. To write it into comics that are already in your library, use 'Write Metadata' on the page of a volume, or select volumes in Mass Edit (Volumes page) and click 'Write Metadata'. This runs in the background (see System > Tasks).

This is only done for CBZ files that contain a single issue. Other formats (like CBR) can't be changed this way; enable 'Convert' in Media Management to turn them into CBZ first.
