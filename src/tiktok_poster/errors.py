"""エラー階層。すべてこのモジュールに集約する（新しい例外もここに追加）。"""
from __future__ import annotations


class TikTokPosterError(Exception):
    """このライブラリの全エラーの基底クラス。"""


class ConfigError(TikTokPosterError):
    """設定・環境変数の不足や不正。"""


class ValidationError(TikTokPosterError):
    """投稿データ（動画ファイル・タイトル等）の検証失敗。"""


class AuthError(TikTokPosterError):
    """OAuthトークンの取得・更新失敗。"""


class UploadError(TikTokPosterError):
    """アップロードAPI呼び出しの失敗。"""


class AdapterUnavailableError(TikTokPosterError):
    """アダプタが利用不可（依存パッケージ未導入・認証情報なし等）。"""


class AllAdaptersFailedError(TikTokPosterError):
    """全アダプタが失敗。adapter名→失敗理由の対応を保持する。"""

    def __init__(self, failures: dict[str, str]) -> None:
        self.failures = dict(failures)
        lines = ", ".join(f"{name}: {reason}" for name, reason in failures.items())
        super().__init__(f"all adapters failed ({lines})")
