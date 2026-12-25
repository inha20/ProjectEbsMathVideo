"""DB 흐름, 용량 차단, Firebase 로그인 검사. ORACLE_DSN이 있으면 오라클에서 돈다."""

import os
from unittest import mock

import pytest
from fastapi.testclient import TestClient

from database import quota_guard
from main import app


def test_playlist_progress_dashboard():
    with TestClient(app) as client:
        playlist = client.post("/api/playlists/", json={"name": "함" * 100}).json()
        video_id = 1
        url = f"/api/playlists/{playlist['id']}"
        assert client.post(f"{url}/videos", json={"video_id": video_id}).status_code == 200
        assert client.get(url).json()["videos"][0]["id"] == video_id
        for _ in range(2):
            body = {"video_id": video_id, "watched_seconds": 60, "quiz_score": 40}
            assert client.post("/api/videos/progress", json=body).status_code == 200
        dash = client.get("/api/videos/dashboard/me").json()
        assert dash["total_watched"] == 1 and dash["avg_quiz_score"] == 40
        assert dash["weak_topics"]
        assert client.post("/api/videos/recommendations", json={"user_id": 1}).status_code == 200
        assert client.delete(f"{url}/videos/{video_id}").status_code == 200
        assert client.delete(url).status_code == 200


def test_blocked_when_db_is_full():
    with mock.patch.object(quota_guard, "blocked", return_value=True):
        client = TestClient(app)
        assert client.get("/").status_code == 503
        assert client.get("/api/playlists/").status_code == 503
        assert client.get("/health").status_code == 200


def test_quota_threshold():
    with mock.patch.object(quota_guard.engine.dialect, "name", "oracle"):
        for ratio, expected in ((0.89, False), (0.90, True)):
            quota_guard._next = 0
            with mock.patch.object(quota_guard, "used_bytes", return_value=int(quota_guard.quota * ratio) + 1):
                assert quota_guard.blocked() is expected
    quota_guard._next, quota_guard._blocked = 0, False


def test_firebase_login_separates_users():
    env = {"FIREBASE_PROJECT_ID": "demo", "FIREBASE_WEB_API_KEY": "public-key"}
    with mock.patch.dict("os.environ", env), TestClient(app) as client, \
         mock.patch("core.auth.verify_firebase_token", side_effect=lambda token: token):
        a, b = {"Authorization": "Bearer user-a"}, {"Authorization": "Bearer user-b"}
        assert client.get("/api/auth-config").json() == {"apiKey": "public-key"}
        assert client.get("/api/playlists/").status_code == 401
        assert client.post("/api/users/login", data={"username": "x", "password": "y"}).status_code == 404
        playlist = client.post("/api/playlists/", json={"name": "a"}, headers=a).json()
        url = f"/api/playlists/{playlist['id']}"
        assert client.get(url, headers=b).status_code == 404
        assert client.post(f"{url}/videos", json={"video_id": 1}, headers=b).status_code == 404
        assert client.delete(f"{url}/videos/1", headers=b).status_code == 404
        assert client.get("/api/videos/dashboard/1", headers=b).status_code == 403
        assert client.delete(url, headers=a).status_code == 200


@pytest.mark.skipif(quota_guard.engine.dialect.name == "sqlite", reason="서버 DB에서만 실행")
def test_usage_query():
    with TestClient(app):
        assert quota_guard.used_bytes() > 0
