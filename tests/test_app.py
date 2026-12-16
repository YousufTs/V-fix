import asyncio

import pytest
from fastapi.testclient import TestClient

from app import main
from app.services import search


client = TestClient(main.app)


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    async def instant(_seconds):
        return None

    monkeypatch.setattr(search.asyncio, "sleep", instant)
    monkeypatch.setattr(search.config, "GEMINI_API_KEY", "")
    monkeypatch.setattr(search.config, "YOUTUBE_API_KEY", "")
    monkeypatch.setattr(search.config, "CACHE_PATH", str(tmp_path / "cache.sqlite3"))
    monkeypatch.setattr(search, "_limiter", None)
    client.cookies.clear()


@pytest.mark.parametrize(
    ("lang", "direction", "text"),
    [
        ("en", "ltr", "Upload photo"),
        ("ru", "ltr", "Загрузить фото"),
        ("ar", "rtl", "رفع صورة"),
    ],
)
def test_index_renders_each_language(lang, direction, text):
    response = client.get(f"/?lang={lang}")
    assert response.status_code == 200
    assert f'dir="{direction}"' in response.text
    assert text in response.text
    assert response.cookies.get("lang") == lang


def test_unknown_language_falls_back_to_english():
    response = client.get("/?lang=xx")
    assert 'lang="en"' in response.text


def test_search_requires_photo_or_text():
    response = client.post("/search", data={"problem": "   "})
    assert "Upload a photo or describe your problem." in response.text


def test_search_rejects_non_image():
    response = client.post(
        "/search", files={"photo": ("notes.txt", b"hello", "text/plain")}
    )
    assert "isn&#39;t an image" in response.text


def test_search_with_text_returns_video_at_timestamp():
    response = client.post("/search", data={"problem": "faucet keeps dripping"})
    assert "youtube-nocookie.com/embed/zMH61Yabdj0?start=62" in response.text
    assert "1:02" in response.text
    assert "faucet keeps dripping" in response.text


def test_search_with_photo():
    response = client.post(
        "/search", files={"photo": ("sink.jpg", b"\xff\xd8\xff", "image/jpeg")}
    )
    assert "embed/zMH61Yabdj0" in response.text


def test_timestamp_format():
    video = search.VideoMatch("id", "t", "c", 3725, "r")
    assert video.timestamp == "1:02:05"


def test_parse_chapters_and_duration():
    from app.services.youtube import parse_chapters, parse_duration

    assert parse_duration("PT1H2M3S") == 3723
    assert parse_chapters("0:00 Intro\n1:02 - Remove cartridge\nno stamp") == [(0, "Intro"), (62, "Remove cartridge")]
    assert parse_chapters("only 1:02 here") == []


def live(monkeypatch, candidates, picks, watch=None, calls=None):
    from app.services.gemini import Analysis, Pick
    from app.services.youtube import Candidate

    monkeypatch.setattr(search.config, "GEMINI_API_KEY", "g")
    monkeypatch.setattr(search.config, "YOUTUBE_API_KEY", "y")

    class FakeGemini:
        def __init__(self, *args):
            pass

        async def analyze(self, problem, image, mime):
            if calls is not None:
                calls["analyze"] = calls.get("analyze", 0) + 1
            return Analysis("dripping faucet", ["fix dripping faucet"])

        async def rank(self, summary, found, lang):
            return [Pick(*p) for p in picks]

        async def find_start(self, candidate, summary, lang):
            if watch is None:
                raise RuntimeError("video unavailable")
            return Pick(candidate.video_id, *watch)

    async def fake_search(client, key, queries):
        if calls is not None:
            calls["youtube"] = calls.get("youtube", 0) + 1
        return [Candidate(v, f"Title {v}", "Channel", duration_seconds=600) for v in candidates]

    monkeypatch.setattr(search, "Gemini", FakeGemini)
    monkeypatch.setattr(search, "search_videos", fake_search)


def test_live_search_uses_watched_start(monkeypatch):
    live(monkeypatch, ["aaa", "bbb"], [("aaa", 30, "r1"), ("bbb", 10, "r2")], watch=(95, "Кран"))
    response = client.post("/search?lang=ru", data={"problem": "кран капает"})
    assert "aaa?start=95" in response.text
    assert "Кран" in response.text
    assert "bbb" in response.text
    assert "Demo mode" not in response.text


def test_live_search_falls_back_to_ranking_start(monkeypatch):
    live(monkeypatch, ["aaa"], [("aaa", 30, "r1")])
    response = client.post("/search", data={"problem": "faucet"})
    assert "aaa?start=30" in response.text


def test_live_search_without_videos(monkeypatch):
    live(monkeypatch, [], [])
    response = client.post("/search", data={"problem": "faucet"})
    assert "Couldn&#39;t find a video" in response.text


def test_live_search_failure_shows_error(monkeypatch):
    live(monkeypatch, ["aaa"], [])

    async def broken(*args):
        raise RuntimeError("quota")

    monkeypatch.setattr(search, "search_videos", broken)
    response = client.post("/search", data={"problem": "faucet"})
    assert "Search is unavailable" in response.text


def test_repeated_search_is_served_from_cache(monkeypatch):
    calls = {}
    live(monkeypatch, ["aaa"], [("aaa", 30, "r1")], watch=(95, "r"), calls=calls)
    first = client.post("/search", data={"problem": "Faucet  drips!"})
    second = client.post("/search", data={"problem": "faucet drips"})
    assert "aaa?start=95" in first.text and "aaa?start=95" in second.text
    assert calls == {"analyze": 1, "youtube": 1}


def test_cache_is_per_language_and_photo(monkeypatch):
    calls = {}
    live(monkeypatch, ["aaa"], [("aaa", 30, "r1")], calls=calls)
    client.post("/search", data={"problem": "faucet"})
    client.post("/search?lang=ru", data={"problem": "faucet"})
    client.post("/search", data={"problem": "faucet"}, files={"photo": ("a.png", b"img", "image/png")})
    assert calls["analyze"] == 3
    assert calls["youtube"] == 1


def test_failed_search_is_not_cached(monkeypatch):
    calls = {}
    live(monkeypatch, [], [], calls=calls)
    client.post("/search", data={"problem": "faucet"})
    client.post("/search", data={"problem": "faucet"})
    assert calls["analyze"] == 2


def test_rate_limiter_windows():
    from app.services.ratelimit import RateLimiter, Rule

    now = [0.0]
    limiter = RateLimiter([Rule(2, 60), Rule(3, 3600, per_client=False)], clock=lambda: now[0])
    assert limiter.allow("a") and limiter.allow("a")
    assert not limiter.allow("a")
    assert limiter.allow("b")
    assert not limiter.allow("c")
    now[0] = 61
    assert not limiter.allow("a")
    now[0] = 3601
    assert limiter.allow("a")


def test_live_searches_are_rate_limited_but_cache_hits_are_not(monkeypatch):
    monkeypatch.setattr(search.config, "RATE_PER_MINUTE", 2)
    live(monkeypatch, ["aaa"], [("aaa", 30, "r1")])
    assert "aaa?start=30" in client.post("/search", data={"problem": "one"}).text
    assert "aaa?start=30" in client.post("/search", data={"problem": "two"}).text
    limited = client.post("/search?lang=ru", data={"problem": "three"})
    assert "Слишком много поисков" in limited.text
    assert "aaa?start=30" in client.post("/search", data={"problem": "one"}).text


def test_client_ip_uses_trusted_proxy_hops(monkeypatch):
    from starlette.requests import Request

    def request(xff):
        headers = [(b"x-forwarded-for", xff.encode())] if xff else []
        return Request({"type": "http", "headers": headers, "client": ("10.0.0.1", 1)})

    assert main.client_ip(request("6.6.6.6, 1.2.3.4")) == "10.0.0.1"
    monkeypatch.setattr(main.config, "TRUSTED_PROXY_HOPS", 1)
    assert main.client_ip(request("6.6.6.6, 1.2.3.4")) == "1.2.3.4"
    assert main.client_ip(request("")) == "10.0.0.1"
    monkeypatch.setattr(main.config, "TRUSTED_PROXY_HOPS", 2)
    split = Request({"type": "http", "client": ("10.0.0.1", 1),
                     "headers": [(b"x-forwarded-for", b"6.6.6.6"), (b"x-forwarded-for", b"1.2.3.4, 5.5.5.5")]})
    assert main.client_ip(split) == "1.2.3.4"


def test_denied_requests_do_not_store_state():
    from app.services.ratelimit import RateLimiter, Rule

    limiter = RateLimiter([Rule(5, 60), Rule(1, 3600, per_client=False)])
    assert limiter.allow("a")
    for i in range(100):
        assert not limiter.allow(f"ip{i}")
    assert len(limiter.hits) == 2


def test_gemini_retries_when_model_is_overloaded(monkeypatch):
    from google.genai import errors

    from app.services import gemini

    attempts = []

    class Response:
        text = '{"ok": true}'

    async def generate_content(model, **kwargs):
        attempts.append(model)
        if len(attempts) <= 2:
            raise errors.ServerError(503, {"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}})
        return Response()

    async def instant(_):
        return None

    monkeypatch.setattr(gemini.asyncio, "sleep", instant)
    client = gemini.Gemini("key", "lite", "flash")
    monkeypatch.setattr(client.client.aio.models, "generate_content", generate_content)
    assert asyncio.run(client._json("hi", {})) == {"ok": True}
    assert attempts == ["lite", "flash", "lite"]


def test_gemini_does_not_retry_bad_requests(monkeypatch):
    from google.genai import errors

    from app.services import gemini

    attempts = []

    async def generate_content(model, **kwargs):
        attempts.append(model)
        raise errors.ClientError(400, {"error": {"code": 400, "message": "bad", "status": "INVALID_ARGUMENT"}})

    client = gemini.Gemini("key", "lite", "flash")
    monkeypatch.setattr(client.client.aio.models, "generate_content", generate_content)
    with pytest.raises(errors.ClientError):
        asyncio.run(client._json("hi", {}))
    assert attempts == ["lite"]


def test_client_ip_prefers_trusted_header(monkeypatch):
    from starlette.requests import Request

    def request(headers):
        return Request({"type": "http", "client": ("10.0.0.1", 1),
                        "headers": [(k.encode(), v.encode()) for k, v in headers.items()]})

    monkeypatch.setattr(main.config, "CLIENT_IP_HEADER", "True-Client-IP")
    monkeypatch.setattr(main.config, "TRUSTED_PROXY_HOPS", 1)
    assert main.client_ip(request({"true-client-ip": "8.8.8.8", "x-forwarded-for": "1.2.3.4"})) == "8.8.8.8"
    assert main.client_ip(request({"x-forwarded-for": "1.2.3.4"})) == "1.2.3.4"
