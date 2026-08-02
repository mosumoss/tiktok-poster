from dataclasses import replace

import pytest

from tiktok_poster.adapters.browser import BrowserAdapter
from tiktok_poster.errors import UploadError
from tiktok_poster.models import VideoPost


def make_post(video_file):
    return VideoPost(video_path=video_file, title="t #tag")


def test_unavailable_without_cookies_setting(config):
    bare = replace(config, cookies_file=None)
    adapter = BrowserAdapter(bare, uploader=lambda *a, **k: [])
    ok, reason = adapter.available()
    assert not ok and "TIKTOK_COOKIES_FILE" in reason


def test_unavailable_when_cookie_file_missing(config):
    adapter = BrowserAdapter(config, uploader=lambda *a, **k: [])
    ok, reason = adapter.available()
    assert not ok and "Cookie" in reason


def test_available_with_cookie_file(config):
    config.cookies_file.write_text("# Netscape cookies", encoding="utf-8")
    adapter = BrowserAdapter(config, uploader=lambda *a, **k: [])
    ok, _ = adapter.available()
    assert ok


def test_post_success(config, video_file):
    calls = {}

    def uploader(path, description, cookies):
        calls.update(path=path, description=description, cookies=cookies)
        return []

    result = BrowserAdapter(config, uploader=uploader).post(make_post(video_file))
    assert result.adapter == "browser"
    assert result.status == "UPLOADED"
    assert calls["description"] == "t #tag"
    assert calls["cookies"] == str(config.cookies_file)


def test_post_reported_failure(config, video_file):
    adapter = BrowserAdapter(config, uploader=lambda *a, **k: ["sample.mp4"])
    with pytest.raises(UploadError, match="reported failure"):
        adapter.post(make_post(video_file))


def test_post_wraps_oss_exception(config, video_file):
    def boom(*args, **kwargs):
        raise RuntimeError("selector not found")

    adapter = BrowserAdapter(config, uploader=boom)
    with pytest.raises(UploadError, match="selector not found"):
        adapter.post(make_post(video_file))
