# tiktok-poster

TikTok自動投稿基盤。**公式Content Posting APIをプライマリ**、**OSS（ブラウザ自動化）を保険のフォールバック**とするアダプタ切替型。

```
VideoPost ──▶ FallbackPublisher ──▶ ① OfficialApiAdapter（公式API・推奨）
                                    ② BrowserAdapter（OSS・緊急避難）
                    失敗したら次のアダプタへ自動フォールバック
```

## Status
- Created: 2026-07-04
- Stage: 基盤完成（公式APIの認証情報待ち）
- Last touched: 2026-07-04

## セットアップ

```bash
cd ~/Desktop/development/active/tiktok-poster
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# 設定（実値はユーザーがnanoで記入する）
cp .env.example .env && nano .env
```

## 使い方

```bash
tiktok-poster check                                   # アダプタ利用可否の診断
tiktok-poster post video.mp4 --title "テスト #tag"    # 投稿（デフォルトprivate）
tiktok-poster post video.mp4 --title "本番" --privacy public
```

Pythonから:

```python
from pathlib import Path
from tiktok_poster import Config, VideoPost, load_env_file
from tiktok_poster.cli import build_publisher

load_env_file(Path(".env"))
publisher = build_publisher(Config.from_env())
result = publisher.post(VideoPost(video_path=Path("video.mp4"), title="hello"))
print(result.adapter, result.status)
```

## テスト

```bash
source .venv/bin/activate
python -m pytest --cov=tiktok_poster --cov-report=term-missing
```

## 構造

```
src/tiktok_poster/
├── models.py          # VideoPost / PostResult / Privacy（immutable・検証つき）
├── config.py          # 環境変数ベース設定（.env.exampleが正）
├── errors.py          # エラー階層（全例外ここに集約）
├── token_store.py     # アクセストークン永続化（var/tokens.json）
├── publisher.py       # Publisherインターフェース + FallbackPublisher
├── adapters/
│   ├── official.py    # 公式 Content Posting API（FILE_UPLOAD・チャンク・ポーリング）
│   └── browser.py     # OSS tiktok-uploader ラッパー（遅延import）
└── cli.py             # check / post コマンド
tests/                 # 全モジュールのユニットテスト（HTTP・OSSはスタブ注入）
MAINTENANCE.md         # 壊れた時の修正ガイド（症状→修正場所）★保守はまずここを読む
```

## 運用メモ

- **公式APIが使えるようになるまでの手順**: developers.tiktok.com でアプリ登録 → Content Posting API を追加 → `video.publish` スコープ申請 → OAuth認可で refresh_token 取得 → `.env` に記入
- audit（審査）通過まで公式API経由の投稿は**強制的に非公開**になる
- browserアダプタはToS違反リスクあり。育成中アカウントでは使わない。使う前に `/safety-check` でOSSを審査し、`pip install -e ".[browser]"` + Cookie設定を行う
