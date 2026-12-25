"""tests/test_pages.py - 메인 화면과 헬스 체크"""

from fastapi.testclient import TestClient

from main import app


def test_index_and_health():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200


def test_no_demo_login():
    with TestClient(app) as client:
        res = client.post("/api/users/login", data={"username": "demo_student", "password": "1234"})
        assert res.status_code == 401
        assert client.get("/api/videos/dashboard/1").status_code == 200
