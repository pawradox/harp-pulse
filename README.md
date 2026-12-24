# Harp Press

A local web app that shows harp news, events and performance videos. Click a headline to read the original article.

## Run locally

With Python 3.9 or newer and internet access, run this command from the repository directory.

```sh
python3 app.py
```

Open [Harp Press](http://127.0.0.1:8000). Press Ctrl+C in the terminal to stop the server. No packages or API keys are needed.

## Scrolling

Each tab downloads the available listing metadata once and reveals more as you scroll. Use Load more for keyboard navigation. Without JavaScript the full list is visible. The source feeds provide a finite selection, and Events ends at the last curated month.

## How stories are picked

The app searches Google News RSS for harpists and harp performances in the US English edition. It checks headlines for relevant terms, removes duplicate links and similar headlines, and alternates between the two categories when possible. Within each category it favors recent articles and a mix of publishers. Searches combine recent results with unrestricted dates. Different headlines may still cover the same event.

The first visit each day fetches a fresh edition. Results are cached for an hour, and an open page reloads hourly. If a feed fails or no stories match, the cache expires after five minutes. Reload to retry after that interval. The footer shows how many feeds responded successfully.

## Test

Run `python3 -m unittest` for offline filtering and ranking tests. Edit `FEEDS` and `TOPIC` in `app.py` to change sources and keywords.

## Events

Open [Events](http://127.0.0.1:8000/events) for curated organizer links. Include special events and intensives, and omit routine class and workshop series. Update EVENTS in events.py with dates in chronological order, then restart the server. A slash separates the first and last days of a multi-day event. The page shows all upcoming sessions by month and hides past events and empty months. In-person listings show only venue-based attendance options on the organizer page.

## Videos

[Videos](http://127.0.0.1:8000/videos) reads public YouTube channel feeds and video listings for Amy Turk, Harp Twins and HarpistKT. It also searches YouTube across nine performance topics. [Discover more artists](http://127.0.0.1:8000/videos?discover=1) excludes the three regular channels. All matching uploads returned by those sources are shown, newest first across channels and formats. Relative ages are estimated for sorting, exact dates take precedence for duplicates, and undated uploads appear last. Title filtering can miss nonperformance posts. Thumbnails load from YouTube and links open the original videos. No API key or local video storage is needed.

## Northflank deployment

1. Create a project on the Sandbox plan and add a private PostgreSQL database.
2. Create a combined build and deployment service from this repository's main branch. Use the root Dockerfile and one instance.
3. Link the database connection string to the service as the runtime secret POSTGRES_URI (DATABASE_URL also works). Keep the database private. Do not put credentials in Git or build arguments.
4. Expose HTTP port 8080 and set an HTTP health check on /healthz. The container starts Waitress and honors the PORT environment variable.
5. Verify /, /events, /videos and /videos?discover=1 on the service URL. The health check only tests the web process.

The database user needs permission to create the harp_feeds table on startup. The app stores the most recent nonempty parsed result per source. A failed refresh can reuse the previous snapshot, and the footer marks older results. This is an on-demand cache, not a permanent archive. Event listings remain in events.py. Without a connection string, only the in-memory cache is used.

To test the hosted entry point locally, install requirements.txt in a virtual environment and run python3 app.py --serve. This listens on all interfaces, unlike the local development command above.
