"""Finds the YouTube video (and the second) that solves a user's problem.

Pipeline: photo/text -> Gemini problem summary + search queries -> YouTube Data API
candidates -> Gemini ranks them -> Gemini watches the best one to find the start second.
Without GEMINI_API_KEY and YOUTUBE_API_KEY it returns demo data.
"""

import asyncio
import logging
from dataclasses import dataclass, field

import httpx

from app import config
from app.services.gemini import Gemini
from app.services.youtube import search_videos

log = logging.getLogger(__name__)


class SearchError(Exception):
    pass


class NoResults(SearchError):
    pass


@dataclass
class VideoMatch:
    video_id: str
    title: str
    channel: str
    start_seconds: int
    reason: str

    @property
    def timestamp(self) -> str:
        minutes, seconds = divmod(self.start_seconds, 60)
        hours, minutes = divmod(minutes, 60)
        if hours:
            return f"{hours}:{minutes:02d}:{seconds:02d}"
        return f"{minutes}:{seconds:02d}"

    @property
    def embed_url(self) -> str:
        return f"https://www.youtube-nocookie.com/embed/{self.video_id}?start={self.start_seconds}&rel=0"

    @property
    def watch_url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.video_id}&t={self.start_seconds}s"

    @property
    def thumbnail_url(self) -> str:
        return f"https://i.ytimg.com/vi/{self.video_id}/mqdefault.jpg"


@dataclass
class SearchResult:
    query: str
    best: VideoMatch
    alternatives: list[VideoMatch] = field(default_factory=list)
    from_photo: bool = False
    is_demo: bool = False


DEMO_QUERY = "how to fix a leaking faucet"

DEMO_VIDEOS = [
    VideoMatch(
        video_id="zMH61Yabdj0",
        title="How to Repair a Leaking Faucet | This Old House",
        channel="This Old House",
        start_seconds=62,
        reason="Shows how to get a stuck handle off and swap the worn cartridge, the most common cause of a dripping faucet.",
    ),
    VideoMatch(
        video_id="SYPFon69vKs",
        title="How to Fix a Leaky Faucet | The Home Depot",
        channel="The Home Depot",
        start_seconds=20,
        reason="Short step-by-step for two-handle compression faucets.",
    ),
    VideoMatch(
        video_id="DX-OLwqFdHI",
        title="How To Fix A Dripping or Leaky Double Handle Faucet",
        channel="Lowe's Home Improvement",
        start_seconds=35,
        reason="Covers replacing washers and O-rings on double-handle faucets.",
    ),
]


def is_live() -> bool:
    return bool(config.GEMINI_API_KEY and config.YOUTUBE_API_KEY)


async def demo_solution(problem: str, image: bytes | None) -> SearchResult:
    await asyncio.sleep(1.6)
    best, *alternatives = DEMO_VIDEOS
    return SearchResult(
        query=problem or DEMO_QUERY,
        best=best,
        alternatives=alternatives,
        from_photo=image is not None,
        is_demo=True,
    )


async def find_solution(problem: str, image: bytes | None, lang: str, image_mime: str | None = None) -> SearchResult:
    if not is_live():
        return await demo_solution(problem, image)
    try:
        return await live_solution(problem, image, lang, image_mime)
    except SearchError:
        raise
    except Exception as exc:
        log.exception("search pipeline failed")
        raise SearchError(str(exc)) from exc


async def live_solution(problem: str, image: bytes | None, lang: str, image_mime: str | None) -> SearchResult:
    gemini = Gemini(config.GEMINI_API_KEY, config.GEMINI_MODEL, config.GEMINI_FALLBACK_MODEL)
    analysis = await gemini.analyze(problem, image, image_mime)

    async with httpx.AsyncClient(timeout=15) as client:
        candidates = await search_videos(client, config.YOUTUBE_API_KEY, analysis.queries)
    if not candidates:
        raise NoResults(analysis.summary)

    picks = await gemini.rank(analysis.summary, candidates, lang)
    if not picks:
        raise NoResults(analysis.summary)

    by_id = {c.video_id: c for c in candidates}
    best = picks[0]
    try:
        best = await gemini.find_start(by_id[best.video_id], analysis.summary, lang)
    except Exception:
        log.warning("could not watch %s, using ranking estimate", best.video_id, exc_info=True)

    def to_match(pick) -> VideoMatch:
        video = by_id[pick.video_id]
        return VideoMatch(video.video_id, video.title, video.channel, pick.start_seconds, pick.reason)

    return SearchResult(
        query=problem or analysis.queries[0],
        best=to_match(best),
        alternatives=[to_match(p) for p in picks[1:3]],
        from_photo=image is not None,
    )
