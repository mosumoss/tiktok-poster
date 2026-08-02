"""OSSフォールバックアダプタ（保険経路）。

wkaisertexas/tiktok-uploader（Playwright + Cookie方式）の薄いラッパー。
非公式手段のためToS違反リスクがある。育成中の本番アカウントでは使わず、
公式APIが使えない場合の緊急避難としてのみ使うこと。

依存は遅延import。`pip install -e ".[browser]"` するまで official のみで動く。
インストール前に /safety-check を実行すること。
"""
from __future__ import annotations

import importlib.util
from typing import Any, Callable

from ..config import Config
from ..errors import AdapterUnavailableError, UploadError
from ..models import PostResult, VideoPost

OSS_PACKAGE = "tiktok_uploader"  # pip名は tiktok-uploader


def _default_uploader() -> Callable[..., Any]:
    """OSSのupload_video関数を遅延ロードする。ライブラリのAPIが変わったらここを直す。"""
    try:
        from tiktok_uploader.upload import upload_video
    except ImportError as exc:
        raise AdapterUnavailableError(
            f"{OSS_PACKAGE} が未インストール (pip install -e '.[browser]')"
        ) from exc
    return upload_video


class BrowserAdapter:
    """ブラウザ自動化でアップロードする。Cookieファイル（Netscape形式）が必要。"""

    name = "browser"

    def __init__(self, config: Config, uploader: Callable[..., Any] | None = None) -> None:
        self._config = config
        self._uploader = uploader

    def available(self) -> tuple[bool, str]:
        if self._uploader is None and importlib.util.find_spec(OSS_PACKAGE) is None:
            return False, f"{OSS_PACKAGE} が未インストール"
        cookies = self._config.cookies_file
        if cookies is None:
            return False, "TIKTOK_COOKIES_FILE が未設定"
        if not cookies.is_file():
            return False, f"Cookieファイルが無い: {cookies}"
        return True, "ok"

    def post(self, post: VideoPost) -> PostResult:
        uploader = self._uploader or _default_uploader()
        try:
            # upload_video は失敗した動画のリストを返す（空 = 成功）
            failed = uploader(
                str(post.video_path),
                description=post.title,
                cookies=str(self._config.cookies_file),
            )
        except AdapterUnavailableError:
            raise
        except Exception as exc:  # OSS側の例外は型が安定しないため広く受ける
            raise UploadError(f"browser upload failed: {exc}") from exc
        if failed:
            raise UploadError(f"browser upload reported failure: {failed}")
        return PostResult(adapter=self.name, status="UPLOADED")
