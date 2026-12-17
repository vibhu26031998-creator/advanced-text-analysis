"""
End-to-end auth tests using FastAPI's TestClient + an isolated SQLite
DB file, so running this suite never touches your real textanalysis.db.
"""
import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ["DATABASE_URL"] = "sqlite:///./test_textanalysis.db"

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True, scope="module")
def cleanup_db():
    yield
    try:
        os.remove("./test_textanalysis.db")
    except FileNotFoundError:
        pass


def test_login_page_loads():
    res = client.get("/login")
    assert res.status_code == 200
    assert "Sign in" in res.text or "Log In" in res.text


def test_dashboard_redirects_when_not_logged_in():
    res = client.get("/", follow_redirects=False)
    assert res.status_code in (303, 307)


def test_register_and_login_flow():
    res = client.post("/register", data={
        "name": "Test User",
        "email": "testuser@example.com",
        "password": "SuperSecret123",
        "role": "analyst",
    }, follow_redirects=False)
    assert res.status_code == 303

    res2 = client.post("/login", data={
        "email": "testuser@example.com",
        "password": "SuperSecret123",
    }, follow_redirects=False)
    assert res2.status_code == 303
    assert "session_token" in res2.cookies


def test_wrong_password_rejected():
    res = client.post("/login", data={
        "email": "testuser@example.com",
        "password": "wrong-password",
    })
    assert res.status_code == 401
