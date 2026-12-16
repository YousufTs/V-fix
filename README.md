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
  services/ratelimit.py  per-IP and site-wide limits on live searches
  templates/           base, index and HTMX partials
  static/              css, js, logo
tests/                 pytest
```

## Deploy to Render

`render.yaml` describes a free Python web service.

1. Sign in at https://render.com with GitHub.
2. **New → Blueprint**, pick this repository, click **Apply**.
3. Enter `GEMINI_API_KEY` and `YOUTUBE_API_KEY` when asked.

Every push to `main` redeploys. The free plan sleeps after 15 minutes without traffic (the first visit then takes about a minute) and its disk is wiped on restart, so the cache and rate-limit counters start empty after each deploy or wake-up.

## Roadmap

1. ~~UI with demo data~~
2. ~~Text / photo → Gemini → YouTube Data API → best video and second~~
3. ~~Cache~~
4. ~~Rate limiting~~
5. ~~Deploy to Render~~
6. Compiled Tailwind

## Configuration

Copy `.env.example` to `.env` and fill in:

- `GEMINI_API_KEY` — free at https://aistudio.google.com/apikey
- `YOUTUBE_API_KEY` — Google Cloud console → enable **YouTube Data API v3** → Credentials → API key

Without both keys the site shows demo results. YouTube transcripts are not fetched directly (YouTube blocks most server IPs); Gemini watches the chosen video instead.

Results are cached in SQLite (`CACHE_PATH`, default `.cache/vfix.sqlite3`) for `CACHE_HOURS` (default 168 = 7 days): the same problem text (case and punctuation ignored), language and photo returns instantly, and each YouTube search query is cached separately so similar problems reuse quota.

Live searches (not cache hits) are rate-limited in memory: `RATE_PER_MINUTE` (5) and `RATE_PER_DAY` (30) per IP, `RATE_GLOBAL_PER_DAY` (300) for the whole site; `0` disables a limit. Behind a reverse proxy set `TRUSTED_PROXY_HOPS` to the number of proxies that append to `X-Forwarded-For`, otherwise every visitor shares the proxy's IP. If the edge proxy overwrites a header with the visitor IP, set `CLIENT_IP_HEADER` instead (on Render: `True-Client-IP`).
