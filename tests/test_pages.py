"""tests/test_pages.py - 메인 화면과 헬스 체크"""

from fastapi.testclient import TestClient

from main import app


def test_index_and_health():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
