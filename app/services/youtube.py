"""YouTube Data API v3: search candidates and read their details."""

import re
from dataclasses import dataclass, field

import httpx

API = "https://www.googleapis.com/youtube/v3"
CHAPTER_RE = re.compile(r"^\s*\(?((?:\d{1,2}:)?\d{1,2}:\d{2})\)?\s*[-–—:|]?\s*(.+?)\s*$")
DURATION_RE = re.compile(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")


@dataclass
class Candidate:
    video_id: str
    title: str
    channel: str
    description: str = ""
    duration_seconds: int = 0
    chapters: list[tuple[int, str]] = field(default_factory=list)


def to_seconds(stamp: str) -> int:
    seconds = 0
    for part in stamp.split(":"):
        seconds = seconds * 60 + int(part)
    return seconds


def parse_duration(value: str) -> int:
    match = DURATION_RE.fullmatch(value or "")
    if not match:
        return 0
    days, hours, minutes, seconds = (int(g or 0) for g in match.groups())
    return ((days * 24 + hours) * 60 + minutes) * 60 + seconds


def parse_chapters(description: str) -> list[tuple[int, str]]:
    chapters = []
    for line in description.splitlines():
        match = CHAPTER_RE.match(line)
        if match:
            chapters.append((to_seconds(match.group(1)), match.group(2)))
    return chapters if len(chapters) >= 2 else []


async def search_videos(client: httpx.AsyncClient, api_key: str, queries: list[str], per_query: int = 5) -> list[Candidate]:
    ids: list[str] = []
    for query in queries:
        response = await client.get(f"{API}/search", params={
            "key": api_key, "part": "snippet", "q": query, "type": "video",
            "maxResults": per_query, "videoEmbeddable": "true", "safeSearch": "moderate",
        })
        response.raise_for_status()
        for item in response.json().get("items", []):
            video_id = item["id"]["videoId"]
            if video_id not in ids:
                ids.append(video_id)
    if not ids:
        return []

    response = await client.get(f"{API}/videos", params={
        "key": api_key, "part": "snippet,contentDetails", "id": ",".join(ids),
    })
    response.raise_for_status()
    found = {}
    for item in response.json().get("items", []):
        snippet = item["snippet"]
        description = snippet.get("description", "")
        found[item["id"]] = Candidate(
            video_id=item["id"],
            title=snippet.get("title", ""),
            channel=snippet.get("channelTitle", ""),
            description=description,
            duration_seconds=parse_duration(item.get("contentDetails", {}).get("duration", "")),
            chapters=parse_chapters(description),
        )
    return [found[i] for i in ids if i in found]
