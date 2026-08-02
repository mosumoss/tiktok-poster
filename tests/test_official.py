import pytest

from tiktok_poster.adapters.official import (
    CHUNK_SIZE,
    SINGLE_UPLOAD_MAX,
    OfficialApiAdapter,
    iter_chunk_ranges,
    plan_chunks,
)
from tiktok_poster.errors import AuthError, UploadError
from tiktok_poster.models import VideoPost
from tiktok_poster.token_store import TokenSet, load_tokens, save_tokens

MB = 1024 * 1024


# --- チャンク計算 ---


def test_plan_chunks_small():
    assert plan_chunks(1024) == (1024, 1)
    assert plan_chunks(SINGLE_UPLOAD_MAX) == (SINGLE_UPLOAD_MAX, 1)


def test_plan_chunks_large():
    size = 105 * MB
    chunk_size, count = plan_chunks(size)
    assert chunk_size == CHUNK_SIZE
    assert count == 10  # 余り5MBは最終チャンクに結合


def test_iter_chunk_ranges_covers_whole_file():
    size = 105 * MB
    ranges = iter_chunk_ranges(size)
    assert ranges[0] == (0, CHUNK_SIZE - 1)
    assert ranges[-1][1] == size - 1
    total = sum(end - start + 1 for start, end in ranges)
    assert total == size


# --- 投稿フロー（FakeSessionで全HTTPをスタブ） ---


def refresh_body():
    return {"access_token": "at-1", "refresh_token": "rt-1", "expires_in": 86400}


def init_body():
    return {
        "data": {"publish_id": "pub-1", "upload_url": "https://upload.example.com/u"},
        "error": {"code": "ok"},
    }


def status_body(status, fail_reason=None):
    data = {"status": status}
    if fail_reason:
        data["fail_reason"] = fail_reason
    return {"data": data, "error": {"code": "ok"}}


def make_adapter(config, fake_session_cls, fake_response_cls, bodies):
    session = fake_session_cls([fake_response_cls(status_code=code, body=b) for code, b in bodies])
    adapter = OfficialApiAdapter(config, session=session, sleep=lambda _s: None)
    return adapter, session


def test_full_post_flow(config, video_file, fake_session_cls, fake_response_cls):
    adapter, session = make_adapter(
        config,
        fake_session_cls,
        fake_response_cls,
        [
            (200, refresh_body()),
            (200, init_body()),
            (200, {}),  # PUT chunk
            (200, status_body("PROCESSING_UPLOAD")),
            (200, status_body("PUBLISH_COMPLETE")),
        ],
    )
    result = adapter.post(VideoPost(video_path=video_file, title="hello"))
    assert result.status == "PUBLISH_COMPLETE"
    assert result.publish_id == "pub-1"
    assert result.adapter == "official"
    methods = [method for method, _url, _kw in session.calls]
    assert methods == ["POST", "POST", "PUT", "POST", "POST"]
    # refresh後のトークンが保存されている
    stored = load_tokens(config.token_file)
    assert stored is not None and stored.access_token == "at-1"
    # Content-Range が正しい
    put_headers = session.calls[2][2]["headers"]
    assert put_headers["Content-Range"] == "bytes 0-1023/1024"


def test_reuses_stored_token(config, video_file, fake_session_cls, fake_response_cls):
    save_tokens(
        config.token_file,
        TokenSet(access_token="cached", refresh_token="rt", expires_at=9999999999.0),
    )
    adapter, session = make_adapter(
        config,
        fake_session_cls,
        fake_response_cls,
        [(200, init_body()), (200, {}), (200, status_body("PUBLISH_COMPLETE"))],
    )
    result = adapter.post(VideoPost(video_path=video_file, title="hello"))
    assert result.status == "PUBLISH_COMPLETE"
    init_headers = session.calls[0][2]["headers"]
    assert init_headers["Authorization"] == "Bearer cached"


def test_publish_failed_status(config, video_file, fake_session_cls, fake_response_cls):
    adapter, _ = make_adapter(
        config,
        fake_session_cls,
        fake_response_cls,
        [
            (200, refresh_body()),
            (200, init_body()),
            (200, {}),
            (200, status_body("FAILED", fail_reason="spam_risk")),
        ],
    )
    with pytest.raises(UploadError, match="spam_risk"):
        adapter.post(VideoPost(video_path=video_file, title="hello"))


def test_api_error_envelope(config, video_file, fake_session_cls, fake_response_cls):
    adapter, _ = make_adapter(
        config,
        fake_session_cls,
        fake_response_cls,
        [
            (200, refresh_body()),
            (200, {"data": {}, "error": {"code": "rate_limit_exceeded", "message": "slow down"}}),
        ],
    )
    with pytest.raises(UploadError, match="rate_limit_exceeded"):
        adapter.post(VideoPost(video_path=video_file, title="hello"))


def test_401_raises_auth_error(config, video_file, fake_session_cls, fake_response_cls):
    adapter, _ = make_adapter(
        config, fake_session_cls, fake_response_cls, [(401, {"error": "unauthorized"})]
    )
    with pytest.raises(AuthError, match="401"):
        adapter.post(VideoPost(video_path=video_file, title="hello"))


def test_chunk_upload_http_error(config, video_file, fake_session_cls, fake_response_cls):
    adapter, _ = make_adapter(
        config,
        fake_session_cls,
        fake_response_cls,
        [(200, refresh_body()), (200, init_body()), (500, {})],
    )
    with pytest.raises(UploadError, match="chunk upload failed"):
        adapter.post(VideoPost(video_path=video_file, title="hello"))


def test_available(config):
    ok, _ = OfficialApiAdapter(config, session=object()).available()
    assert ok


def test_unavailable_without_creds(config):
    from dataclasses import replace

    bare = replace(config, client_key=None)
    ok, reason = OfficialApiAdapter(bare, session=object()).available()
    assert not ok and "CLIENT_KEY" in reason

    no_token = replace(config, refresh_token=None)
    ok, reason = OfficialApiAdapter(no_token, session=object()).available()
    assert not ok and "トークン" in reason
