# Paw Press

A local web app that picks up to five animal news stories each day. Click a headline to read the original article.

## Run locally

With Python 3.9 or newer and internet access, run this command from the repository directory.

```sh
python3 app.py
```

Open [Paw Press](http://127.0.0.1:8000). Press Ctrl+C in the terminal to stop the server. No packages or API keys are needed.

## How stories are picked

The app reads RSS feeds from The Guardian, BBC News, The New York Times, The Independent and ScienceDaily. It matches animal names in headlines and removes duplicate links and similar headlines. Keyword matching can miss species or include unrelated stories.

Today's stories come first, using the server's local date. Within each group, dog, cat and pet headlines get an eight-hour ranking boost. Each previous pick from the same publisher reduces its score by six hours. On quiet days, dated stories from the past week fill open spots. The list can be shorter than five.

The first visit each day fetches a fresh edition. Results are cached for an hour, and an open page reloads hourly. If a feed fails or no stories match, the cache expires after five minutes. Reload to retry after that interval. The footer shows how many feeds responded successfully.

## Test

Run `python3 -m unittest` for offline filtering and ranking tests. Edit `FEEDS` and `TOPIC` in `app.py` to change sources and keywords.
