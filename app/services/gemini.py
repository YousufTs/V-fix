"""Gemini calls: understand the problem, rank videos, find the start second."""

import asyncio
import json
from dataclasses import dataclass

from google import genai
from google.genai import errors, types

from app.services.youtube import Candidate

RETRY_DELAYS = (0, 1.5, 3)

LANG_NAMES = {"en": "English", "ru": "Russian", "ar": "Arabic"}


@dataclass
class Analysis:
    summary: str
    queries: list[str]


@dataclass
class Pick:
    video_id: str
    start_seconds: int
    reason: str


def _schema(properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties)}


def _is_transient(exc: errors.APIError) -> bool:
    return isinstance(exc, errors.ServerError) or exc.code == 429


class Gemini:
    def __init__(self, api_key: str, model: str, fallback_model: str = ""):
        self.client = genai.Client(api_key=api_key)
        self.models = [m for m in (model, fallback_model) if m]

    async def _json(self, contents, schema: dict, **config) -> dict:
        failure: errors.APIError | None = None
        for delay in RETRY_DELAYS:
            if delay:
                await asyncio.sleep(delay)
            for model in self.models:
                try:
                    response = await self.client.aio.models.generate_content(
                        model=model,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json", response_schema=schema, **config
                        ),
                    )
                    return json.loads(response.text)
                except errors.APIError as exc:
                    if not _is_transient(exc):
                        raise
                    failure = exc
        raise failure

    async def analyze(self, problem: str, image: bytes | None, image_mime: str | None) -> Analysis:
        prompt = (
            "A user needs a YouTube video that shows how to solve their problem.\n"
            f"User's description (may be empty): {problem!r}\n"
            + ("A photo of the problem is attached.\n" if image else "")
            + "Describe the concrete problem in one English sentence, then write 3 short, "
            "different YouTube search queries in English that would find a how-to video fixing it."
        )
        parts = [types.Part(text=prompt)]
        if image:
            parts.insert(0, types.Part.from_bytes(data=image, mime_type=image_mime or "image/jpeg"))
        data = await self._json(
            types.Content(role="user", parts=parts),
            _schema({"summary": {"type": "string"}, "queries": {"type": "array", "items": {"type": "string"}}}),
        )
        queries = [q.strip() for q in data.get("queries", []) if q.strip()][:3]
        summary = data.get("summary", "").strip() or problem
        return Analysis(summary=summary, queries=queries or [summary])

    async def rank(self, summary: str, candidates: list[Candidate], lang: str) -> list[Pick]:
        listing = []
        for c in candidates:
            chapters = "; ".join(f"{s}s {t}" for s, t in c.chapters[:20])
            listing.append(
                f"id={c.video_id} | {c.title} | {c.channel} | {c.duration_seconds}s"
                + (f" | chapters: {chapters}" if chapters else "")
                + f" | {c.description[:300]!r}"
            )
        prompt = (
            f"Problem: {summary}\n\nCandidate YouTube videos:\n" + "\n".join(listing)
            + "\n\nPick the up to 3 videos most likely to show the fix, best first. For each, "
            "estimate the second where the actual fix starts (use chapters if present, otherwise 0) "
            f"and give a one-sentence reason in {LANG_NAMES.get(lang, 'English')}."
        )
        item = _schema({"video_id": {"type": "string"}, "start_seconds": {"type": "integer"}, "reason": {"type": "string"}})
        data = await self._json(prompt, _schema({"picks": {"type": "array", "items": item}}))
        known = {c.video_id: c for c in candidates}
        picks = []
        for p in data.get("picks", []):
            c = known.get(p.get("video_id"))
            if c and all(c.video_id != q.video_id for q in picks):
                picks.append(Pick(c.video_id, clamp(p.get("start_seconds", 0), c.duration_seconds), p.get("reason", "")))
        return picks

    async def find_start(self, candidate: Candidate, summary: str, lang: str) -> Pick:
        prompt = (
            f"Problem: {summary}\nWatch this video and find the second where the part that "
            "actually fixes this problem begins (skip intros, sponsors and talking). "
            f"Give a one-sentence reason in {LANG_NAMES.get(lang, 'English')}."
        )
        data = await self._json(
            types.Content(role="user", parts=[
                types.Part(file_data=types.FileData(file_uri=f"https://www.youtube.com/watch?v={candidate.video_id}")),
                types.Part(text=prompt),
            ]),
            _schema({"start_seconds": {"type": "integer"}, "reason": {"type": "string"}}),
            media_resolution=types.MediaResolution.MEDIA_RESOLUTION_LOW,
        )
        return Pick(candidate.video_id, clamp(data.get("start_seconds", 0), candidate.duration_seconds), data.get("reason", ""))


def clamp(seconds, duration: int) -> int:
    try:
        seconds = max(0, int(seconds))
    except (TypeError, ValueError):
        return 0
    return seconds if not duration or seconds < duration else 0
