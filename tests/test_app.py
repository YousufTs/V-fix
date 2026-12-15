import pytest
from fastapi.testclient import TestClient

from app import main
from app.services import search


client = TestClient(main.app)


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    async def instant(_seconds):
        return None

    monkeypatch.setattr(search.asyncio, "sleep", instant)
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
