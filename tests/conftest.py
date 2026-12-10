# tests/conftest.py

import pytest

from app import create_app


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