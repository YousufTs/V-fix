# Vfix

Describe a problem or upload a photo — Vfix finds the YouTube video that solves it and the exact second to start watching.

Available in English, Russian and Arabic (RTL).

> **Status:** stage 1 — the UI works end to end with demo data. The real AI + YouTube search comes in stage 2.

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
                              transcripts with timestamps (+ chapters as fallback)
                                                             │
                                                             ▼
                              Gemini picks the best video + start second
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
  services/search.py   find_solution() — demo data now, real pipeline later
  templates/           base, index and HTMX partials
  static/              css, js, logo
tests/                 pytest
```

## Roadmap

1. ~~UI with demo data~~
2. Text → Gemini search queries → YouTube Data API → show videos
3. Transcripts → pick the best second
4. Photo → Gemini vision → same pipeline
5. Cache, rate limiting, compiled Tailwind, deploy to Render

## Configuration

Copy `.env.example` to `.env` and fill in `GEMINI_API_KEY` and `YOUTUBE_API_KEY` (needed from stage 2).
