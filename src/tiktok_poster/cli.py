"""CLIエントリポイント。

使い方:
  tiktok-poster check                              # アダプタの利用可否を診断
  tiktok-poster post video.mp4 --title "テスト"    # 投稿（official→browserの順に試行）
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .adapters import BrowserAdapter, OfficialApiAdapter
from .config import Config, load_env_file
from .errors import TikTokPosterError
from .models import Privacy, VideoPost
from .publisher import FallbackPublisher, Publisher


def build_publisher(config: Config) -> FallbackPublisher:
    """config.adapter_order に従ってフォールバックチェーンを組む。"""
    factories: dict[str, callable] = {
        "official": lambda: OfficialApiAdapter(config),
        "browser": lambda: BrowserAdapter(config),
    }
    adapters: list[Publisher] = [factories[name]() for name in config.adapter_order]
    return FallbackPublisher(adapters)


def cmd_check(config: Config) -> int:
    publisher = build_publisher(config)
    all_ok = False
    for adapter in publisher.adapters:
        ok, reason = adapter.available()
        mark = "✅" if ok else "❌"
        print(f"{mark} {adapter.name}: {reason}")
        all_ok = all_ok or ok
    return 0 if all_ok else 1


def cmd_post(config: Config, args: argparse.Namespace) -> int:
    post = VideoPost(
        video_path=Path(args.video),
        title=args.title,
        privacy=Privacy.from_label(args.privacy),
    )
    result = build_publisher(config).post(post)
    print(f"✅ posted via {result.adapter}: status={result.status} publish_id={result.publish_id}")
    return 0


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tiktok-poster", description="TikTok自動投稿基盤")
    parser.add_argument("--env", default=".env", help=".envファイルのパス（default: ./.env）")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="アダプタの利用可否を診断")
    post = sub.add_parser("post", help="動画を投稿")
    post.add_argument("video", help="動画ファイルパス（mp4推奨）")
    post.add_argument("--title", required=True, help="キャプション（ハッシュタグ含む）")
    post.add_argument(
        "--privacy", default="private", help="public / friends / private（default: private）"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = make_parser().parse_args(argv)
    load_env_file(Path(args.env))
    try:
        config = Config.from_env()
        if args.command == "check":
            return cmd_check(config)
        return cmd_post(config, args)
    except TikTokPosterError as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
