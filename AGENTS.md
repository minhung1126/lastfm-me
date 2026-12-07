# AGENTS.md

這個 repo 是一個 Last.fm scrobble 備份與靜態回顧專案。目標是抓取使用者 recent tracks，將資料保存在 repo 中，並產生可直接部署至 GitHub Pages 的靜態音樂歷史回顧網站（目前每日自動排程備份已停用，僅保留手動觸發）。

## 工作原則

- 主要語言是 Python（後端資料抓取與建置）與原生 HTML / CSS / ES Modules（靜態前端），且刻意不使用第三方套件（無 pip 依賴、無 Node.js build step）。
- 不要把 API key、使用者 token、`.env` 或任何 secret commit 進 repo。
- `data/scrobbles.jsonl` 與 `site/` 是預期由 `generated` 分支追蹤的輸出；`main` 只保留程式、靜態網站原始碼（`web/`）、workflow、文件與 README。
- `generated` 是 machine-managed deployment/data branch，不是開發基底：不要從它開 feature branch 或 PR；source 變更由 `main` 單向產生輸出到 `generated`。
- 不要手動編輯 `site/` 建置輸出；請修改 `web/` 或 `scripts/lastfm_me/site_builder.py` 後執行 `scripts/build_site.py` 重新產生。
- 文件以繁體中文為主。

## 常用命令

完整驗證：

```bash
python3 scripts/validate.py
```

需要分開執行時仍可使用 `python3 -m compileall scripts` 與 `python3 -m unittest discover -s tests -v`。

建置靜態回顧網站並本地預覽（輸出至暫存目錄，不污染 `main`）：

```bash
git show origin/generated:data/scrobbles.jsonl > .tmp/scrobbles.jsonl
python3 scripts/build_site.py --data .tmp/scrobbles.jsonl --output .tmp/site
python3 -m http.server --directory .tmp/site 8000
```

抓取 Last.fm 資料並更新 `generated` worktree：

```bash
export LASTFM_API_KEY="..."
export LASTFM_USERNAME="..."
python3 scripts/fetch_lastfm.py --data ../lastfm-me-generated/data/scrobbles.jsonl
python3 scripts/build_site.py --data ../lastfm-me-generated/data/scrobbles.jsonl --output ../lastfm-me-generated/site --web-dir web --username "$LASTFM_USERNAME"
```

## 重要檔案

- `scripts/fetch_lastfm.py`：Last.fm CLI / orchestration 相容入口。
- `scripts/lastfm_me/lastfm_client.py`：HTTP、retry、pagination 與 raw Last.fm normalization。
- `scripts/lastfm_me/enrichment.py`：缺失專輯與曲長補查（`track.getInfo`）。
- `scripts/lastfm_me/sync.py`：fetch window 與資料合併 orchestration。
- `scripts/lastfm_me/scrobbles.py`：scrobble ID、merge、名稱與 entity key 共用規則。
- `scripts/lastfm_me/storage.py`：JSONL storage。
- `scripts/lastfm_me/periods.py`：timezone 與期間共用規則。
- `scripts/lastfm_me/analysis/rankings.py`、`insights.py`、`recap.py`：純 Python 分析輔助模組。
- `scripts/lastfm_me/manifests.py`：靜態網站 manifest metadata contract。
- `scripts/lastfm_me/site_builder.py`：詞典編碼 `history.json` 匯出、章節與里程碑計算、靜態網站打包。
- `scripts/build_site.py`：靜態網站建置 CLI 入口。
- `scripts/validate.py`：CI 共用 validation entrypoint。
- `web/`：靜態前端原始碼（`index.html`、`styles/`、`js/`、`assets/`）。
- `.github/workflows/update-lastfm.yml`：手動觸發的資料抓取、靜態網站建置、`generated` 分支 commit 與 GitHub Pages 部署（每日自動排程已停用）。
- `.github/workflows/deploy-site.yml`：當 `main` 的 `web/**` 或 `scripts/**` 更新時重新建置並部署 GitHub Pages。
- `docs/development.md`：開發、部署、資料格式。
- `docs/site-design.md`：網站體驗、時間窗、統計與設計規則。

## API 與資料注意事項

Last.fm `user.getRecentTracks` 每頁最多 200 筆，但可以翻頁。此 repo 預設單次最多抓 100 頁，約 20,000 筆。若第一次回填 400 天仍抓不完，調高 `LASTFM_FETCH_MAX_PAGES` 或手動 workflow 的 `max_pages`。

增量更新會從現有最新 scrobble 往前重抓 72 小時作為冗餘；同一筆 scrobble 需合併 metadata，不要用空 album 或空圖片覆蓋既有補齊資料。

`user.getRecentTracks` 可能不含 album。`scripts/fetch_lastfm.py` 預設會用 `track.getInfo` 補查缺失專輯，並用 `album_source` 標記來源。

統計時間窗使用 `LASTFM_TIMEZONE`，預設 `Asia/Taipei`。預設排除未結束的今天，只統計完整本地日。

`track.getInfo` 同時用於補查曲長，存為 `duration_ms`（毫秒）。時數僅為已知完整曲長 × scrobble 的估計，必須顯示涵蓋率；不以未知曲長或平均曲長補估。
