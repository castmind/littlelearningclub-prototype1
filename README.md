# Little Learning Club

Little Learning Club is a Python web app for early learners. It offers 21 short activities across three learner profiles, with picture choices and spoken feedback. After its first successful online load, the app can run every activity and play its narration offline.

## Run it locally

Requires Python 3.10 or newer. From the project directory, run:

```bash
python3 app.py
```

Open [http://localhost:3000](http://localhost:3000). To use another port, pass `--port 3001`.

## How it works

- **Content** lives in `content.json`. `club_content.py` validates quiz answers and narration references before the app starts.
- **Game logic** lives in `game.py`. Python renders each quiz and exploration screen, including hints, answer feedback, and the next action.
- **Delivery** lives in `app.py`. The server uses Python’s standard library and serves both individual views and a snapshot of those same views for offline play.
- **Browser behavior** lives in `browser.js` and `sw.js`. They handle focus, narration playback, and offline storage. Python derives the service worker’s cache version from the actual content and assets.

The catalog is small enough to render every valid state at startup. This keeps navigation stateless and lets the browser reuse Python’s results offline. The built-in server is intended for local development and demos.

## Test and debug

```bash
python3 -m unittest discover -s tests -v
```

The tests cover all activity choices, invalid catalog entries, HTTP responses, and cache version changes. GitHub Actions runs the suite on Python 3.10 and 3.12.

- **Change an activity.** Edit `content.json` and restart the server. Answer indices start at zero. A picture token can include an accessible label after a pipe, as in `🌙|Moon`. Update the narration map and bundled MP3 if you change spoken wording.
- **Check offline play.** Open the app over HTTPS or localhost. Once the service worker is active, switch the browser to offline mode, reload, and try an activity you haven’t played.
- **Check a fresh build.** Close existing app tabs before reopening so the new worker can take over. During development, a fresh browser profile also gives you a clean cache.

The bundled prototype includes personalized names and narration. Review those assets before sharing the repository publicly.
