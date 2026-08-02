import pytest

from tiktok_poster.errors import AllAdaptersFailedError, UploadError
from tiktok_poster.models import PostResult, VideoPost
from tiktok_poster.publisher import FallbackPublisher


class StubAdapter:
    def __init__(self, name, ok=True, reason="ok", result=None, error=None):
        self.name = name
        self._ok = ok
        self._reason = reason
        self._result = result
        self._error = error
        self.post_calls = 0

    def available(self):
        return self._ok, self._reason

    def post(self, post):
        self.post_calls += 1
        if self._error:
            raise self._error
        return self._result


def make_post(video_file):
    return VideoPost(video_path=video_file, title="t")


def test_first_adapter_wins(video_file):
    result = PostResult(adapter="a", status="OK")
    first = StubAdapter("a", result=result)
    second = StubAdapter("b", result=PostResult(adapter="b", status="OK"))
    got = FallbackPublisher([first, second]).post(make_post(video_file))
    assert got.adapter == "a"
    assert second.post_calls == 0


def test_falls_back_when_unavailable(video_file):
    first = StubAdapter("a", ok=False, reason="no creds")
    second = StubAdapter("b", result=PostResult(adapter="b", status="OK"))
    got = FallbackPublisher([first, second]).post(make_post(video_file))
    assert got.adapter == "b"


def test_falls_back_on_error(video_file):
    first = StubAdapter("a", error=UploadError("boom"))
    second = StubAdapter("b", result=PostResult(adapter="b", status="OK"))
    got = FallbackPublisher([first, second]).post(make_post(video_file))
    assert got.adapter == "b"
    assert first.post_calls == 1


def test_all_failed_collects_reasons(video_file):
    first = StubAdapter("a", ok=False, reason="no creds")
    second = StubAdapter("b", error=UploadError("boom"))
    with pytest.raises(AllAdaptersFailedError) as excinfo:
        FallbackPublisher([first, second]).post(make_post(video_file))
    assert excinfo.value.failures == {"a": "unavailable: no creds", "b": "boom"}


def test_available_aggregates():
    ok, reason = FallbackPublisher([StubAdapter("a", ok=False, reason="x")]).available()
    assert not ok
    assert "a: x" in reason
    ok, reason = FallbackPublisher([StubAdapter("a")]).available()
    assert ok


def test_empty_adapters_rejected():
    with pytest.raises(ValueError):
        FallbackPublisher([])
