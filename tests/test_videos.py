"""tests/test_videos.py - 영상 검색, 재생목록 담기, 학습 기록"""

import asyncio
import uuid
from contextlib import contextmanager
from unittest import mock

from fastapi.testclient import TestClient

from database import SessionLocal
from main import app
from models import Video
from services.ebs_service import ebs_service
from services.youtube_service import youtube_service


@contextmanager
def new_student():
    """다른 테스트의 기록과 섞이지 않게, 매번 새 사용자로 접속한다."""
    env = {"FIREBASE_PROJECT_ID": "demo", "FIREBASE_WEB_API_KEY": "public-key"}
    with mock.patch.dict("os.environ", env), TestClient(app) as client, \
         mock.patch("core.auth.verify_firebase_token", side_effect=lambda token: token):
        client.headers["Authorization"] = f"Bearer {uuid.uuid4().hex}"
        yield client


def all_videos():
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(ebs_service.search_videos(max_results=999))
    finally:
        loop.close()


def test_every_sample_video_opens_a_search():
    videos = all_videos()
    assert len(videos) > 200
    for video in videos:
        assert video["url"].startswith("https://www.youtube.com/results?search_query=EBS+")


def test_search_with_two_words_and_youtube_results():
    with new_student() as client:
        res = client.post("/api/videos/search", json={"query": "중2 일차함수", "max_results": 12}).json()
    sources = [video["source"] for video in res["results"]]
    assert "ebs" in sources and "youtube" in sources and len(sources) <= 12
    for video in res["results"]:
        assert "demo_" not in video["url"]


def test_live_youtube_search_follows_difficulty():
    fake = mock.MagicMock()
    fake.search().list().execute.return_value = {"items": [{"id": {"videoId": "abc"}}]}
    fake.videos().list().execute.return_value = {"items": [{
        "id": "abc",
        "snippet": {"title": "이차함수", "channelTitle": "채널", "thumbnails": {}},
    }]}
    with mock.patch.object(youtube_service, "_youtube", fake):
        loop = asyncio.new_event_loop()
        try:
            hard = loop.run_until_complete(youtube_service.search_videos("이차함수", difficulty="hard"))
        finally:
            loop.close()
    assert hard[0]["difficulty"] == "hard"
    assert "심화" in fake.search().list.call_args.kwargs["q"]


def test_add_search_result_to_playlist():
    video = {**all_videos()[0]}
    with new_student() as client:
        playlist = client.post("/api/playlists/", json={"name": "내 목록"}).json()
        url = f"/api/playlists/{playlist['id']}"
        assert client.post(f"{url}/videos", json={"video": video}).json()["added"] is True
        assert client.post(f"{url}/videos", json={"video": video}).json()["added"] is False
        saved = client.get(url).json()["videos"]
        assert [v["url"] for v in saved] == [video["url"]]
        bad = {**video, "url": "javascript:alert(1)"}
        assert client.post(f"{url}/videos", json={"video": bad}).status_code == 422
        assert client.post(f"{url}/videos", json={"video_id": 999999}).status_code == 404
        assert client.delete(f"{url}/videos/{saved[0]['id']}").status_code == 200
        assert client.delete(url).status_code == 200


def test_one_student_cannot_change_what_another_sees():
    original = {**all_videos()[2]}
    with new_student() as first:
        playlist = first.post("/api/playlists/", json={"name": "a"}).json()
        url = f"/api/playlists/{playlist['id']}"
        changed = {**original, "title": "바꿔 쓴 제목"}
        assert first.post(f"{url}/videos", json={"video": changed}).json()["added"] is True
        # 같은 주소는 제목이 달라도 한 재생목록에 두 번 담기지 않는다.
        assert first.post(f"{url}/videos", json={"video": original}).json()["added"] is False
    with new_student() as second:
        playlist = second.post("/api/playlists/", json={"name": "b"}).json()
        url = f"/api/playlists/{playlist['id']}"
        assert second.post(f"{url}/videos", json={"video": original}).json()["added"] is True
        assert [v["title"] for v in second.get(url).json()["videos"]] == [original["title"]]


def test_open_then_rate_shows_on_dashboard():
    video = {**all_videos()[1]}
    with new_student() as client:
        assert client.post("/api/videos/progress", json={"video": video}).status_code == 200
        rated = {"video": video, "quiz_score": 40, "completed": True}
        assert client.post("/api/videos/progress", json=rated).status_code == 200
        dash = client.get("/api/videos/dashboard/me").json()
        assert client.post("/api/videos/progress", json={}).status_code == 404
    assert (dash["total_watched"], dash["total_completed"], dash["topics_studied"]) == (1, 1, 1)
    assert dash["avg_quiz_score"] == 40
    assert dash["weak_topics"][0]["topic"] == video["topic"]
    assert dash["weak_topics"][0]["watch_count"] == 1


def test_old_broken_addresses_are_replaced_on_start():
    with TestClient(app):
        pass
    title = all_videos()[0]["title"]
    db = SessionLocal()
    try:
        old = Video(
            title=title, topic="시험", source="ebs",
            url="https://www.ebsi.co.kr/ebs/lms/player/onStepLsnView.ebs?courseId=S9999",
        )
        db.add(old)
        db.commit()
        old_id = old.id
        with TestClient(app):
            pass
        db.expire_all()
        fixed = db.get(Video, old_id)
        assert fixed.url.startswith("https://www.youtube.com/results?search_query=")
        db.delete(fixed)
        db.commit()
    finally:
        db.close()


def test_search_by_filters_only():
    with new_student() as client:
        res = client.post("/api/videos/search", json={"query": "", "grade": "중2", "difficulty": "easy", "max_results": 12})
    assert res.status_code == 200
    videos = res.json()["results"]
    assert videos and all(v["grade"] == "중2" and v["difficulty"] == "easy" and v["topic"] for v in videos)


def test_very_long_query_can_still_be_saved():
    query = "중학교 2학년 일차함수의 그래프를 그리는 방법과 기울기 그리고 절편을 구하는 문제를 자세하게 알려주는 강의를 찾아주세요"
    with new_student() as client:
        video = client.post("/api/videos/search", json={"query": query, "source": "youtube"}).json()["results"][0]
        playlist = client.post("/api/playlists/", json={"name": "긴 검색어"}).json()
        added = client.post(f"/api/playlists/{playlist['id']}/videos", json={"video": video})
    assert len(video["url"]) <= 500
    assert added.status_code == 200 and added.json()["added"] is True
