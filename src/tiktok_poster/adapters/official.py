"""公式 Content Posting API アダプタ（プライマリ経路）。

APIエンドポイントはすべて下の定数ブロックに集約。TikTok側でパスが変わったら
ここだけ直せばよい。仕様: https://developers.tiktok.com/doc/content-posting-api-get-started
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable

from ..config import Config
from ..errors import AuthError, UploadError
from ..models import PostResult, VideoPost
from ..token_store import TokenSet, load_tokens, save_tokens

# --- エンドポイント定数（変更時はここだけ直す） ---
TOKEN_PATH = "/v2/oauth/token/"
INIT_PATH = "/v2/post/publish/video/init/"
STATUS_PATH = "/v2/post/publish/status/fetch/"

# --- チャンク仕様（公式: 5MB以上64MB以下、最終チャンクは余りを結合可） ---
SINGLE_UPLOAD_MAX = 64 * 1024 * 1024
CHUNK_SIZE = 10 * 1024 * 1024

# --- ステータスポーリング ---
POLL_INTERVAL_SECONDS = 3.0
POLL_TIMEOUT_SECONDS = 300.0
TERMINAL_OK = {"PUBLISH_COMPLETE", "SEND_TO_USER_INBOX"}
TERMINAL_NG = {"FAILED"}


def plan_chunks(video_size: int) -> tuple[int, int]:
    """(chunk_size, total_chunk_count) を返す。64MB以下は1チャンクで送る。"""
    if video_size <= SINGLE_UPLOAD_MAX:
        return video_size, 1
    return CHUNK_SIZE, video_size // CHUNK_SIZE  # 余りは最終チャンクに結合


def iter_chunk_ranges(video_size: int) -> list[tuple[int, int]]:
    """各チャンクの (start, end_inclusive) のリスト。"""
    chunk_size, count = plan_chunks(video_size)
    ranges = []
    for index in range(count):
        start = index * chunk_size
        end = video_size - 1 if index == count - 1 else start + chunk_size - 1
        ranges.append((start, end))
    return ranges


class OfficialApiAdapter:
    """公式APIで FILE_UPLOAD 方式のDirect Postを行う。

    sessionはrequests.Session互換ならよい（テストではスタブを注入する）。
    """

    name = "official"

    def __init__(
        self,
        config: Config,
        session: Any = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._config = config
        if session is None:
            import requests

            session = requests.Session()
        self._session = session
        self._sleep = sleep

    # --- availability ---

    def available(self) -> tuple[bool, str]:
        cfg = self._config
        if not (cfg.client_key and cfg.client_secret):
            return False, "TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET が未設定"
        if not cfg.refresh_token and load_tokens(cfg.token_file) is None:
            return False, "TIKTOK_REFRESH_TOKEN も保存済みトークンも無い"
        return True, "ok"

    # --- auth ---

    def _current_tokens(self) -> TokenSet:
        stored = load_tokens(self._config.token_file)
        if stored is not None and not stored.is_expired():
            return stored
        refresh_token = stored.refresh_token if stored else self._config.refresh_token
        if not refresh_token:
            raise AuthError("no refresh token available")
        return self._refresh(refresh_token)

    def _refresh(self, refresh_token: str) -> TokenSet:
        response = self._session.post(
            self._config.api_base + TOKEN_PATH,
            data={
                "client_key": self._config.client_key,
                "client_secret": self._config.client_secret,
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        body = _json_or_raise(response, AuthError, "token refresh failed")
        if "access_token" not in body:
            raise AuthError(f"token refresh rejected: {body}")
        tokens = TokenSet(
            access_token=body["access_token"],
            refresh_token=body.get("refresh_token", refresh_token),
            expires_at=time.time() + float(body.get("expires_in", 86400)),
        )
        save_tokens(self._config.token_file, tokens)
        return tokens

    # --- posting ---

    def post(self, post: VideoPost) -> PostResult:
        tokens = self._current_tokens()
        publish_id, upload_url = self._init_upload(tokens, post)
        self._upload_file(upload_url, post.video_path)
        status = self._wait_for_terminal_status(tokens, publish_id)
        return PostResult(adapter=self.name, status=status, publish_id=publish_id)

    def _init_upload(self, tokens: TokenSet, post: VideoPost) -> tuple[str, str]:
        chunk_size, chunk_count = plan_chunks(post.video_size)
        response = self._session.post(
            self._config.api_base + INIT_PATH,
            json={
                "post_info": {
                    "title": post.title,
                    "privacy_level": post.privacy.value,
                    "disable_comment": post.disable_comment,
                    "disable_duet": post.disable_duet,
                    "disable_stitch": post.disable_stitch,
                },
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": post.video_size,
                    "chunk_size": chunk_size,
                    "total_chunk_count": chunk_count,
                },
            },
            headers=_bearer(tokens),
        )
        body = _json_or_raise(response, UploadError, "video init failed")
        data = _ok_data(body)
        return data["publish_id"], data["upload_url"]

    def _upload_file(self, upload_url: str, video_path: Path) -> None:
        video_size = video_path.stat().st_size
        with video_path.open("rb") as handle:
            for start, end in iter_chunk_ranges(video_size):
                handle.seek(start)
                chunk = handle.read(end - start + 1)
                response = self._session.put(
                    upload_url,
                    data=chunk,
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Range": f"bytes {start}-{end}/{video_size}",
                    },
                )
                if response.status_code not in (200, 201, 206):
                    raise UploadError(
                        f"chunk upload failed (bytes {start}-{end}): HTTP {response.status_code}"
                    )

    def _wait_for_terminal_status(self, tokens: TokenSet, publish_id: str) -> str:
        deadline = time.monotonic() + POLL_TIMEOUT_SECONDS
        while True:
            response = self._session.post(
                self._config.api_base + STATUS_PATH,
                json={"publish_id": publish_id},
                headers=_bearer(tokens),
            )
            body = _json_or_raise(response, UploadError, "status fetch failed")
            status = _ok_data(body).get("status", "UNKNOWN")
            if status in TERMINAL_OK:
                return status
            if status in TERMINAL_NG:
                reason = _ok_data(body).get("fail_reason", "unknown")
                raise UploadError(f"publish failed: {reason}")
            if time.monotonic() >= deadline:
                raise UploadError(f"status polling timed out (last status: {status})")
            self._sleep(POLL_INTERVAL_SECONDS)


# --- helpers ---


def _bearer(tokens: TokenSet) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens.access_token}"}


def _json_or_raise(response: Any, error_cls: type, context: str) -> dict:
    if response.status_code == 401:
        raise AuthError(f"{context}: HTTP 401 (トークン失効の可能性。MAINTENANCE.md 症状1参照)")
    if response.status_code >= 400:
        raise error_cls(f"{context}: HTTP {response.status_code} {response.text[:300]}")
    try:
        return response.json()
    except ValueError as exc:
        raise error_cls(f"{context}: invalid JSON response") from exc


def _ok_data(body: dict) -> dict:
    error = body.get("error", {})
    if error and error.get("code") not in (None, "", "ok"):
        raise UploadError(f"API error: {error.get('code')} — {error.get('message', '')}")
    return body.get("data", {})
