# Lecture Summarizer

Turns a recorded lecture (.mp3 or .wav) into study notes on the key concepts and formulas, in English, Hindi, Tamil, Telugu or Spanish, using the Gemini API. Each summary is saved in a small SQLite database, so you can open or delete past summaries later.

## How it works

- **Front end:** plain HTML, CSS and JavaScript (`audio.html`, `audio_style.css`, `audio_script.js`). It sends the file to the back end with `fetch`, shows the notes with marked.js and KaTeX, and lists past summaries.
- **Back end:** a Flask API (`audio_server.py`) on port 5001. It checks the upload, sends the audio to Gemini, saves the notes with `db.py` (SQLite) and returns them as JSON.

## API

| Method | Endpoint | What it does |
|---|---|---|
| POST | `/process_audio` | Form data: `audio` (.mp3 or .wav, up to 25 MB) and `language`. Returns `{id, analysis}`. |
| GET | `/summaries` | The latest 20 summaries, newest first (without the notes text). |
| GET | `/summaries/<id>` | One summary with its notes, or 404. |
| DELETE | `/summaries/<id>` | Deletes a summary: 204, or 404 if it doesn't exist. |

Errors come back as `{"error": "..."}` with status 400 (bad input), 404, 413 (file too large) or 500.

## Data handling

- **The audio is never kept.** It is saved under a random temporary name, sent to Gemini, then deleted from the computer and from Gemini's file storage when processing ends, even if processing fails.
- **Only what's needed is stored.** The database keeps the notes, language, file type, file size and time. It does not keep the audio or the original file name.
- **Uploads are checked three ways:** by extension, by the file's first bytes (so a renamed PDF is rejected) and by size (25 MB limit).
- **SQL uses placeholders,** so user input is never pasted into a query.
- **Error details stay in the server log.** The browser only gets a short message.
- **The Gemini API key lives in a git-ignored `.env` file** and never reaches the browser.

## Run it locally

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt
echo "GEMINI_API_KEY=your_key_here" > .env
./.venv/bin/python audio_server.py
```

Then open `audio.html` with the VS Code Live Server extension (`http://127.0.0.1:5500`).

## Tests

```bash
./.venv/bin/python -m pytest -q
```

9 tests cover missing files, wrong file types, renamed files, the size limit, unknown languages, saving, listing and deleting summaries, hidden error details, and checking that the uploaded audio is deleted. The Gemini call is replaced with a stub in the tests, so they need no API key.

## Limitations

- It runs locally and has no login yet, so everyone using the same server sees the same history.
