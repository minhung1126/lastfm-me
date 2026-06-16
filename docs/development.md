# 開發與維護細節

這個 repo 用 GitHub Actions 定期呼叫 Last.fm API，將 recent tracks 累積成 `data/scrobbles.jsonl`，再產生 `charts/` 裡的 SVG 圖表與 README 圖表區塊。日曆週期報告由另一個 workflow 在每日更新成功後接著建立。

## 架構

- `scripts/fetch_lastfm.py`：呼叫 Last.fm `user.getRecentTracks`，抓取新 scrobble，去重後寫回 JSONL。
- `scripts/generate_charts.py`：讀取 JSONL，依本地日切分時間窗，產生排行榜與總覽 SVG。
- `data/scrobbles.jsonl`：長期保存的原始 scrobble 資料，一行一筆 JSON。
- `charts/`：每日產生的圖表檔案，建議直接追蹤在 Git 裡。
- `scripts/plan_calendar_releases.py`：依日曆週期輸出 GitHub Release 快照計畫。
- `scripts/generate_calendar_release_charts.py`：依單一日曆區間產生 release 專用 SVG 圖表。
- `.github/workflows/update-lastfm.yml`：每日資料抓取、README 滾動圖表更新與 commit。
- `.github/workflows/release-calendar-reports.yml`：週、月、季、半年、年日曆報告 release 建立流程。

Last.fm API 文件：<https://www.last.fm/api/show/user.getRecentTracks>

## GitHub Secrets

在 repository settings 裡新增：

- `LASTFM_API_KEY`：Last.fm API key。
- `LASTFM_USERNAME`：要抓取的 Last.fm 使用者名稱。

`user.getRecentTracks` 不需要 OAuth session，但需要 API key。資料會被 commit 到 repo；如果 repo 是公開的，scrobble 歷史也會公開。

## 排程

Workflow 設定為每天台北時間 `00:37` 執行。GitHub Actions 的排程可能因平台負載而延遲，甚至偶爾丟棄 queued job；因此使用非整點附近的分鐘，降低排程尖峰造成的影響。圖表會以完整的昨日作為最新一天，不會把今天尚未完成的資料算進去。

也可以在 GitHub Actions 手動執行 workflow。手動執行時可調整：

- `backfill_days`：第一次沒有資料時，回填幾天；預設 `400`。
- `max_pages`：單次最多抓幾頁 Last.fm API；每頁最多 200 筆，預設 `100`，也就是約 20,000 筆。

其他環境變數：

- `LASTFM_ENRICH_MISSING_ALBUMS`：recent tracks 沒有 album 時，是否用 `track.getInfo` 補查；預設 `true`。
- `LASTFM_ALBUM_ENRICH_MAX`：每次最多補查幾首缺 album 的歌曲；預設 `200`。
- `LASTFM_FETCH_OVERLAP_HOURS`：每次從現有最新 scrobble 往前重抓幾小時；預設 `72`，也就是 3 天。

## Release 快照

日曆週期 release 由 `.github/workflows/release-calendar-reports.yml` 負責。這個 workflow 會在 `Update Last.fm rolling charts` 成功後自動執行，也可以手動執行。它不呼叫 Last.fm API、不修改 `data/scrobbles.jsonl`、不提交 `charts/`；它只 checkout default branch 的最新 commit，執行 `scripts/plan_calendar_releases.py` 產生 release 計畫，再呼叫 `scripts/generate_calendar_release_charts.py` 產生該區間專用圖表，最後用 GitHub CLI 建立 release 並直接上傳散的 SVG 與 manifest。

Python 腳本只負責日曆週期判斷、SVG 產生與打包，不會呼叫 GitHub API，也不會改變 `charts/*.svg` 的產生規則。

Release 使用日曆週期，不沿用 README 圖表的滑動天數時間窗。所有日期都以 `LASTFM_TIMEZONE` 指定的本地時區計算，預設 `Asia/Taipei`。每個 release 會附上散的 `daily-scrobbles.svg`、`top-tracks.svg`、`top-albums.svg`、`top-artists.svg` 和 `manifest.json` assets。GitHub 也會自動提供該 tag 對應的 repo source archive，裡面包含當下的 `data/scrobbles.jsonl`、`charts/` 與 README。

每日滾動圖表與日曆週期報告分成不同 workflow。週期 workflow 透過 `workflow_run` 接在每日 workflow 成功後，避免週期報告重複抓 Last.fm 或與每日 commit 互搶；同時保留清楚的責任邊界。週期差異用不同 tag、release title 和 release asset 區分。

Release asset 目前只輸出 SVG，不額外轉 PNG 或 JPEG。SVG 是 repo 的原生圖表格式、GitHub 可直接顯示、文字清楚且不需要第三方轉檔工具；若之後需要社群平台預覽或不能顯示 SVG 的環境，再另外加入 raster 轉檔流程。

建立規則：

- 週報：星期天到星期六的完整日曆週，會在隔天建立，例如星期日 workflow 建立上一個星期天至星期六的 release。
- 月報：每月 1 日建立上個月的 release。
- 季報：每年 1/1、4/1、7/1、10/1 建立上一季 release，季度固定為 1/1-3/31、4/1-6/30、7/1-9/30、10/1-12/31。
- 半年報：每年 1/1 與 7/1 建立上一個半年度 release，區間固定為 1/1-6/30、7/1-12/31。
- 年報：每年 1/1 建立上一年度 release。

Tag 命名：

- 週報：`lastfm-weekly-YYYY-MM-DD--YYYY-MM-DD`
- 月報：`lastfm-monthly-YYYY-MM`
- 季報：`lastfm-quarterly-YYYY-qN`
- 半年報：`lastfm-half-yearly-YYYY-hN`
- 年報：`lastfm-yearly-YYYY`

手動執行 `Release Last.fm calendar reports` workflow 時可以填 `release_today`，用指定的本地日期判斷當天應建立哪些 release。這主要用於補跑日曆邊界，例如要補 2026-07-01 這天應產生的月報、季報與半年報，就填 `2026-07-01`。

## 本地執行

PowerShell 範例：

```powershell
$env:LASTFM_API_KEY="..."
$env:LASTFM_USERNAME="..."
$env:LASTFM_TIMEZONE="Asia/Taipei"
python scripts/fetch_lastfm.py
python scripts/generate_charts.py
```

只檢查圖表產生流程，不連 Last.fm：

```powershell
python scripts/generate_charts.py
```

如果 `data/scrobbles.jsonl` 還沒有資料，仍會產生「目前沒有足夠資料」的 placeholder 圖。

檢查某一天會產生哪些 release，不連 GitHub：

```powershell
python scripts/plan_calendar_releases.py --today 2026-07-01 --dry-run
```

產生某個日曆區間的 release 專用圖表，不連 GitHub：

```powershell
python scripts/generate_calendar_release_charts.py --start 2026-06-01 --end 2026-06-30 --title "Last.fm 月報 2026-06" --cadence-label "月報" --output-dir calendar-release-charts/2026-06
```

## 資料格式

`data/scrobbles.jsonl` 每行是一筆 scrobble。主要欄位：

- `id`：由 timestamp、artist、track 產生的穩定去重 ID。
- `uts`：Last.fm 回傳的 UTC Unix timestamp。
- `played_at`：UTC ISO 時間。
- `artist`、`album`、`track`：顯示名稱。
- `artist_mbid`、`album_mbid`、`track_mbid`：Last.fm 回傳的 MusicBrainz ID，可能為空。
- `album_source`：`recenttracks` 代表 Last.fm recent tracks 原本就有 album；`track.getInfo` 代表由補查 metadata 得到。
- `album_lookup_status`、`album_lookup_error`：缺專輯補查的持久化狀態；`track_not_found` 代表 Last.fm `track.getInfo` 回傳 API error 6，之後會略過同一首歌，避免重複嘗試。
- `url`：Last.fm track URL。
- `loved`：是否 loved。
- `image`：Last.fm 回傳的圖片 URL 陣列，可能為空。

## 去重與回填

每次抓取會從現有最新 scrobble 往前重疊 72 小時重新抓一次，避免 workflow 剛好失敗、連續中斷或 Last.fm 延遲時漏資料。寫入前會用 `id` 去重並排序；遇到同一筆 scrobble 時會合併資料，避免新抓回來的空 album metadata 覆蓋已補齊的欄位。

第一次執行預設回填 400 天，足以支援前 365 天圖表。若你的 400 天 scrobble 超過 `LASTFM_FETCH_MAX_PAGES * 200`，請手動提高 `max_pages` 再跑一次。

Last.fm `user.getRecentTracks` 只會回傳 scrobble 裡有的 album metadata；如果播放器或 scrobbler 沒送 album，這個欄位可能是空的。此 repo 預設會再呼叫 `track.getInfo`，用 artist/track 或 track MBID 補查專輯名稱。這是 Last.fm 的曲目 metadata，不一定等於當次播放來源的精確專輯版本。

如果 `track.getInfo` 明確回傳 API error 6（Track not found），抓取程式會在該筆資料寫入 `album_lookup_status: "track_not_found"`，後續執行不再反覆補查；若之後 recent tracks 本身帶回 album，這個失敗標記會自動清除。

## 依賴

目前沒有第三方 Python 套件。圖表由 `scripts/generate_charts.py` 直接輸出 SVG，降低 GitHub Actions 失敗面積。
