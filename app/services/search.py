"""Finds the YouTube video (and the second) that solves a user's problem.

Stage 1: returns demo data so the UI can be built end to end.
Later stages replace `find_solution` with the real pipeline:
photo -> Gemini vision description -> search queries -> YouTube Data API
-> transcripts -> Gemini picks the best video and start second.
"""

import asyncio
from dataclasses import dataclass, field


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


async def find_solution(problem: str, image: bytes | None, lang: str) -> SearchResult:
    await asyncio.sleep(1.6)
    best, *alternatives = DEMO_VIDEOS
    return SearchResult(
        query=problem or DEMO_QUERY,
        best=best,
        alternatives=alternatives,
        from_photo=image is not None,
        is_demo=True,
    )
