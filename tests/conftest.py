# tests/conftest.py

import pytest

from app import create_app
from app.views import _login_failures


@pytest.fixture(autouse=True)
def reset_login_failures():
    """每个测试前后清空内存限流表，避免前一个测试的 429 锁定污染后续测试。"""
    _login_failures.clear()
    yield
    _login_failures.clear()


@pytest.fixture()
def app(tmp_path):
    upload_dir = tmp_path / "uploads"
    extras_dir = tmp_path / "extras"
    data_dir = tmp_path / "data"
    upload_dir.mkdir()
    extras_dir.mkdir()
    data_dir.mkdir()

    flask_app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-key",
            "ADMIN_PASSWORD": "test-password",
            "UPLOAD_FOLDER": str(upload_dir),
            "EXTRAS_FOLDER": str(extras_dir),
            "DATABASE": str(data_dir / "files.sqlite3"),
            # 测试环境需设为 False，否则管理员登录态无法在后续请求中保持
            "SESSION_COOKIE_SECURE": False,
        }
    )
    yield flask_app


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def admin_client(client):
    """返回已完成后台登录的测试客户端，供需要鉴权的用例直接复用。"""
    resp = client.post(
        '/admin',
        data={'password': 'test-password'},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    return client