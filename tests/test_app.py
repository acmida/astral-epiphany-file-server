# tests/test_app.py

from app import human_size


def test_human_size():
    assert human_size(0) == "0 B"
    assert human_size(None) == "0 B"
    assert human_size(-100) == "0 B"
    assert human_size(512) == "512 B"
    assert human_size(1024) == "1 KB"
    assert human_size(1536) == "1.5 KB"
    assert human_size(1024 * 1024) == "1 MB"
    assert human_size(1024 * 1024 * 1024) == "1 GB"


def test_404_error_page(client):
    resp = client.get("/this-route-definitely-does-not-exist-404")
    assert resp.status_code == 404


def test_wsgi_entry_importable():
    import run
    assert run.app is not None


def filename():
    import os
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests", "test_app.py")