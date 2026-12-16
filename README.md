# Vfix
HACKATHON PROJECT
Describe a problem or upload a photo — Vfix finds the YouTube video that solves it and the exact second to start watching.

Available in English, Russian and Arabic (RTL).

> **Status:** stage 2 — real search with Gemini + YouTube Data API. Without API keys the site runs in demo mode with sample results.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000. Run tests with `pytest`.

## How it works

```
photo ──► Gemini vision: "what's the problem?" ─┐
                                                 ├─► Gemini: YouTube search queries
text ────────────────────────────────────────────┘          │
                                                             ▼
                              YouTube Data API: 5–10 candidate videos
                                                             │
                                                             ▼
                              Gemini ranks them (titles, descriptions, chapters)
                                                             │
                                                             ▼
                              Gemini watches the best video → start second
                                                             │
                                                             ▼
                              embedded player at ?start=<second> + alternatives
```

## Stack

| Layer | Choice |
|---|---|
| Backend | FastAPI (Python) |
| Pages | Jinja2 templates + HTMX |
| Styles | Tailwind (CDN for now) + `app/static/css/app.css` |
| AI | Google Gemini (text + vision), swappable for OpenAI |
| Video search | YouTube Data API v3 |
| Hosting | Render |

## Project layout

```
app/
  main.py              routes: GET /, POST /search
  i18n.py              EN / RU / AR strings
  config.py            API keys and model names from .env
  services/search.py   find_solution(): live pipeline or demo data
  services/gemini.py   problem summary + queries, ranking, start second
  services/youtube.py  YouTube Data API search + chapters
  services/cache.py    SQLite cache for results and YouTube searches
  templates/           base, index and HTMX partials
  static/              css, js, logo
tests/                 pytest
```

## Roadmap

1. ~~UI with demo data~~
2. ~~Text / photo → Gemini → YouTube Data API → best video and second~~
3. ~~Cache~~
4. Rate limiting, compiled Tailwind, deploy to Render

## Configuration

Copy `.env.example` to `.env` and fill in:

- `GEMINI_API_KEY` — free at https://aistudio.google.com/apikey
- `YOUTUBE_API_KEY` — Google Cloud console → enable **YouTube Data API v3** → Credentials → API key

Without both keys the site shows demo results. YouTube transcripts are not fetched directly (YouTube blocks most server IPs); Gemini watches the chosen video instead.

Results are cached in SQLite (`CACHE_PATH`, default `.cache/vfix.sqlite3`) for `CACHE_HOURS` (default 168 = 7 days): the same problem text (case and punctuation ignored), language and photo returns instantly, and each YouTube search query is cached separately so similar problems reuse quota.
