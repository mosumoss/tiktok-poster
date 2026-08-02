# tiktok-poster — Project-specific rules

## Purpose
TikTok自動投稿基盤（公式Content Posting API＋OSSフォールバックのアダプタ切替型）。
公式APIが使えなくなった時の保険としてOSS経路を持つ。

## Status
- 基盤完成・テストGREEN。公式APIの認証情報（アプリ審査）待ち

## 保守ルール（重要）
- **修正前に必ず `MAINTENANCE.md` を読む**。症状→修正場所の対応表がある
- エンドポイントURL・チャンクサイズ等の外部仕様は `adapters/official.py` 冒頭の定数ブロックに集約されている。仕様変更対応はまずそこだけ見る
- アダプタ追加手順は `publisher.py` のdocstringに3ステップで書いてある
- シークレットは `.env` にユーザーが手動記入（nanoで）。ClaudeがトークンをEdit/Writeしない

## 重要パス
- `src/tiktok_poster/` — 本体（全ファイル200行未満を維持）
- `MAINTENANCE.md` — 障害対応ガイド
- `var/tokens.json` — 自動refreshされたトークン（gitignore済み・消してよい）

## テスト
```bash
source .venv/bin/activate
python -m pytest --cov=tiktok_poster --cov-report=term-missing  # 80%以上を維持
```

## 注意事項
- browserアダプタ（OSS）はToS違反リスクがある。デフォルトでは無効（依存未導入・Cookie未設定）
- OSS `tiktok-uploader` を入れる前に `/safety-check` を実行する

## 調査の出力先
- このプロジェクトに紐づく調査は `./research-output/{date}-{slug}/` に保存
