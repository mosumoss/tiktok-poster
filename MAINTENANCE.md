# MAINTENANCE.md — 障害対応・保守ガイド

> このドキュメントは「このコードを書いたモデルより小さいモデル／将来のセッション」が
> 最小の調査で修正できるように書かれている。**修正の前に必ず該当する症状の節を読むこと。**

## 設計の前提（変えないこと）

1. **アダプタは `post()` / `available()` / `name` の3つだけを持つ**（`publisher.py` の `Publisher` Protocol）。
   新しい投稿手段が必要になっても、この3点セットを実装して追加するだけでよい。
2. **外部仕様（URL・チャンクサイズ・ステータス名）は `adapters/official.py` 冒頭の定数ブロックに集約**。
   TikTok側の変更対応でロジックを書き換える必要はほぼ無い。定数を直す。
3. **HTTPは `session` 注入、OSSは `uploader` 注入**でテスト可能にしてある。
   修正後は必ず `python -m pytest` がGREENであることを確認する。
4. **シークレットはコードに書かない**。`.env` はユーザーが手動編集する。

---

## 症状別の修正場所

### 症状1: `HTTP 401` / `AuthError` / token refresh failed

| 原因候補 | 確認方法 | 修正 |
|---|---|---|
| access_token失効（24h） | `var/tokens.json` の `expires_at` が過去 | 自動refreshされるはず。されないなら `official.py::_current_tokens` を確認 |
| refresh_token失効（365日） | refreshが `invalid_grant` 系エラー | ユーザーに再OAuth認可を依頼し、新しい `TIKTOK_REFRESH_TOKEN` を `.env` に記入してもらう。`var/tokens.json` を削除 |
| `var/tokens.json` が壊れた | JSONとして読めない | ファイルを削除すれば `.env` のrefresh_tokenから再生成される |

### 症状2: 公式APIのエンドポイントが404 / 仕様変更

- `adapters/official.py` の定数 `TOKEN_PATH` / `INIT_PATH` / `STATUS_PATH` を最新ドキュメントに合わせて変更。
- 最新仕様: https://developers.tiktok.com/doc/content-posting-api-get-started
- v2→v3のようなメジャー変更でリクエスト構造自体が変わった場合は
  `_init_upload` / `_wait_for_terminal_status` のJSONボディだけを直す。関数の分割は保つ。

### 症状3: `unaudited clients ... private` / 投稿が全部非公開になる

- コードのバグではない。アプリがTikTokのaudit（審査）未通過。
- 対応: developers.tiktok.com でauditを申請。それまでは `--privacy private` で運用。

### 症状4: `spam_risk` / `rate_limit_exceeded`

- 投稿しすぎ（上限 約25本/日/アカウント）。コードではなく運用の問題。
- 呼び出し側（cron等）の頻度を下げる。リトライを実装する場合は指数バックオフで
  `official.py` ではなく呼び出し側に入れる（この基盤は1回の投稿に責任を持つ設計）。

### 症状5: browserアダプタが失敗する（OSSフォールバック）

| 原因候補 | 確認方法 | 修正 |
|---|---|---|
| Cookie失効 | ログイン画面に飛ばされるエラー | ユーザーにブラウザからCookieを再エクスポートしてもらう（Netscape形式） |
| OSSライブラリが古い（TikTokのUI変更でセレクタ切れ） | `selector` / `timeout` 系のエラー | `pip install -U tiktok-uploader`。**自前でセレクタを直そうとしない**（上流の更新を待つ方が安全） |
| OSSのAPI（関数シグネチャ）が変わった | ImportError / TypeError | `adapters/browser.py::_default_uploader` と `post()` の呼び出し引数だけを新APIに合わせる |
| ライブラリ自体が死んだ | GitHubがアーカイブ済み等 | 代替OSS（haziq-exe/TikTokAutoUploader 等）で新アダプタを書く（下記「アダプタ追加手順」） |

### 症状6: 公式APIが完全に使えなくなった（サービス終了・BAN等）

1. `.env` の `TIKTOK_ADAPTERS=browser` に変更（officialを外すだけで切替完了）
2. OSSの導入: `/safety-check` で審査 → `pip install -e ".[browser]"` → Cookie設定
3. コード変更は不要。これがこの基盤の存在理由。

---

## アダプタ追加手順（3ステップ）

例: 新しい投稿手段 `newway` を追加する場合

1. `src/tiktok_poster/adapters/newway.py` を作成。
   `name = "newway"`、`available() -> (bool, str)`、`post(VideoPost) -> PostResult` を実装。
   エラーは `errors.py` の既存クラス（`UploadError` 等）を投げる。
2. `config.py` の `KNOWN_ADAPTERS` に `"newway"` を追加。
3. `cli.py::build_publisher` の `factories` 辞書に1行追加。

テスト: `tests/test_browser.py` をコピーして書き換えるのが最短。

---

## 動作確認コマンド

```bash
source .venv/bin/activate
python -m pytest --cov=tiktok_poster --cov-report=term-missing   # 全テスト + カバレッジ（80%以上を維持）
tiktok-poster check                                              # 実環境のアダプタ診断
```

## 絶対にやらないこと

- `var/tokens.json` や Cookie をgit commitする（.gitignore済みだが確認すること)
- `.env` にClaudeが値を書き込む（ユーザーがnanoで記入する運用）
- 育成中の本番アカウントでbrowserアダプタを使う（BANリスク）
- テストを回さずに「直った」と報告する
