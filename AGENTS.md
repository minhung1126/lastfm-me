# AGENTS.md

這個 repo 是一個 Last.fm scrobble 自動化專案。目標是定期抓取使用者 recent tracks，將資料保存在 repo 中，並每天產生可直接顯示在 README 的 SVG 圖表。

## 工作原則

- 主要語言是 Python，且目前刻意不使用第三方套件。
- 不要把 API key、使用者 token、`.env` 或任何 secret commit 進 repo。
- `data/scrobbles.jsonl`、`charts/` 和 `periods/` 是預期由 `generated` 分支追蹤的輸出；`main` 只保留程式、workflow、文件與穩定 README。
- `generated` 是 machine-managed deployment/data branch，不是開發基底：不要從它開 feature branch 或 PR；source 變更由 `main` 單向產生輸出到 `generated`。
- 不要手動編輯 `charts/*.svg` 或 `periods/*.md`；請修改 generator 後在 `generated` worktree 或暫存輸出目錄重新產生。淘汰 chart 時同步更新 obsolete output 清單，讓 workflow 移除舊 SVG。
- 文件以繁體中文為主。

## 常用命令

完整驗證：

```powershell
python scripts/validate.py
```

需要分開執行時仍可使用 `python -m compileall scripts` 與 `python -m unittest discover -s tests -v`。

只產生圖表與 generated README：

```powershell
git fetch origin generated
git switch generated
git merge --ff-only origin/generated
git switch main
git worktree add ..\lastfm-me-generated generated
python scripts/generate_charts.py --data ..\lastfm-me-generated\data\scrobbles.jsonl --charts-dir ..\lastfm-me-generated\charts --readme ..\lastfm-me-generated\README.md
```

檢查指定本地日期會產生哪些 release：

```powershell
python scripts/plan_calendar_releases.py --today 2026-07-01 --dry-run
```

產生 release 專用日曆區間圖表：

```powershell
python scripts/generate_calendar_release_charts.py --start 2026-06-01 --end 2026-06-30 --title "Last.fm 月報 2026-06" --cadence-label "月報" --output-dir calendar-release-charts/2026-06
```

抓取 Last.fm 資料並產生圖表：

```powershell
$env:LASTFM_API_KEY="..."
$env:LASTFM_USERNAME="..."
python scripts/fetch_lastfm.py --data ..\lastfm-me-generated\data\scrobbles.jsonl
python scripts/generate_charts.py --data ..\lastfm-me-generated\data\scrobbles.jsonl --charts-dir ..\lastfm-me-generated\charts --readme ..\lastfm-me-generated\README.md
```

## 重要檔案

- `scripts/fetch_lastfm.py`：Last.fm CLI / orchestration 相容入口。
- `scripts/lastfm_me/lastfm_client.py`：HTTP、retry、pagination 與 raw Last.fm normalization。
- `scripts/lastfm_me/enrichment.py`：album enrichment。
- `scripts/lastfm_me/sync.py`：fetch window 與資料合併 orchestration。
- `scripts/lastfm_me/scrobbles.py`：scrobble ID、merge、名稱與 entity key 共用規則。
- `scripts/lastfm_me/storage.py`：JSONL storage。
- `scripts/lastfm_me/periods.py`：timezone 與期間共用規則。
- `scripts/lastfm_me/theme.py`、`scripts/lastfm_me/svg.py`：共用 SVG theme 與 rendering primitives。
- `scripts/generate_charts.py`：rolling charts CLI / compatibility facade。
- `scripts/lastfm_me/catalog.py`：rolling window 與 chart catalog。
- `scripts/lastfm_me/analysis/rankings.py`：排行榜分析。
- `scripts/lastfm_me/analysis/insights.py`：新發現、播放增量、排名變化、歌曲生命線與曲長統計。
- `scripts/lastfm_me/charts/insights.py`：統計總覽與新分析 SVG renderer。
- `scripts/lastfm_me/charts/rolling.py`：rolling SVG renderer。
- `scripts/lastfm_me/pages.py`：period pages / README section。
- `scripts/lastfm_me/rolling.py`：rolling generation orchestration / manifest。
- `scripts/recap_charts.py`：Recap compatibility facade。
- `scripts/lastfm_me/analysis/recap.py`：Recap 純分析。
- `scripts/lastfm_me/charts/recap/renderers.py`：Recap SVG renderers。
- `scripts/lastfm_me/charts/recap/__init__.py`：Recap registry / bundle API。
- `scripts/plan_calendar_releases.py`：calendar release planning CLI / compatibility entrypoint。
- `scripts/lastfm_me/release_calendar.py`：calendar cadence / tag / title / release metadata 規則。
- `scripts/generate_calendar_release_charts.py`：calendar report CLI。
- `scripts/lastfm_me/calendar_reports.py`：calendar report bundle generation。
- `scripts/lastfm_me/manifests.py`：rolling / calendar manifest 共用 contract。
- `scripts/validate.py`：CI 共用 validation entrypoint。
- `.github/workflows/update-lastfm.yml`：每日資料與滾動圖表自動更新，產物只提交到 `generated` 分支。
- `.github/workflows/release-calendar-reports.yml`：日曆週期 GitHub Release 自動建立。
- `docs/development.md`：開發、部署、資料格式。
- `docs/chart-design.md`：圖表意義、時間窗、設計選擇。

## API 與資料注意事項

Last.fm `user.getRecentTracks` 每頁最多 200 筆，但可以翻頁。此 repo 預設單次最多抓 100 頁，約 20,000 筆。若第一次回填 400 天仍抓不完，調高 `LASTFM_FETCH_MAX_PAGES` 或手動 workflow 的 `max_pages`。

每日自動更新會從現有最新 scrobble 往前重抓 72 小時作為冗餘；同一筆 scrobble 需合併 metadata，不要用空 album 或空圖片覆蓋既有補齊資料。

`user.getRecentTracks` 可能不含 album。`scripts/fetch_lastfm.py` 預設會用 `track.getInfo` 補查缺失專輯，並用 `album_source` 標記來源。

統計時間窗使用 `LASTFM_TIMEZONE`，預設 `Asia/Taipei`。所有排行榜排除今天，只看完整本地日。

`track.getInfo` 同時用於補查曲長，存為 `duration_ms`（毫秒）。時數僅為已知完整曲長 × scrobble 的估計，必須顯示涵蓋率；不以未知曲長或平均曲長補估。首頁以近況統計為主，完整年度圖表在 `periods/recap.md`。
