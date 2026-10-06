# 開發與維護細節

這個 repo 用 GitHub Actions 定期呼叫 Last.fm API，將 recent tracks 累積到 `generated` 分支的 `data/scrobbles.jsonl`，再產生同一分支 `charts/` 裡的 SVG 圖表與 `periods/` 期間頁面。`main` 分支保留程式、文件與穩定 README；README 直接顯示總覽與 Recap，並依統計天數連到 `generated` 分支上的排行榜期間頁面。日曆週期報告由另一個 workflow 在每日更新成功後接著建立。

## 架構

- `scripts/fetch_lastfm.py`：薄 CLI / orchestration 入口。
- `scripts/lastfm_me/lastfm_client.py`：Last.fm HTTP、retry、recent tracks pagination 與 raw track normalization。
- `scripts/lastfm_me/enrichment.py`：缺失 album 的 track.getInfo lookup、cache 與持久化失敗狀態。
- `scripts/lastfm_me/sync.py`：backfill/overlap window 與 fetched/existing merge orchestration。
- `scripts/lastfm_me/scrobbles.py`：scrobble ID、metadata merge、名稱正規化與 artist/album/track key。
- `scripts/lastfm_me/storage.py`：JSONL 讀寫與 deterministic ordering。
- `scripts/lastfm_me/periods.py`：timezone、本地日期、期間過濾與日期範圍格式。
- `scripts/lastfm_me/theme.py`、`scripts/lastfm_me/svg.py`：共用 light/dark theme、SVG document、文字與 empty-state rendering primitives。
- `scripts/generate_charts.py`：rolling generation CLI 與舊 import surface 的相容入口。
- `scripts/lastfm_me/catalog.py`：window、Top limit、chart metadata 與 README Recap catalog。
- `scripts/lastfm_me/analysis/rankings.py`：排行榜與每日播放純統計。
- `scripts/lastfm_me/charts/rolling.py`：排行榜、每日線圖、heatmap 與 artist trend SVG renderer。
- `scripts/lastfm_me/pages.py`：period pages 與 README marker section。
- `scripts/lastfm_me/rolling.py`：rolling bundle、manifest 與 generation orchestration。
- `scripts/recap_charts.py`：Recap 舊 import surface 的 compatibility facade。
- `scripts/lastfm_me/analysis/recap.py`：Recap bins、metrics、重逢/遺忘/聆聽狀態等純分析。
- `scripts/lastfm_me/charts/recap/renderers.py`：Recap SVG renderers。
- `scripts/lastfm_me/charts/recap/__init__.py`：Recap chart registry 與 bundle generation API。
- `data/scrobbles.jsonl`：長期保存的原始 scrobble 資料，一行一筆 JSON；由 `generated` 分支追蹤。
- `charts/`：每日產生的圖表檔案；由 `generated` 分支追蹤。
- `periods/`：六種期間的排行榜頁與 `recap.md` 完整回顧；由 `generated` 分支追蹤。
- `scripts/plan_calendar_releases.py`：calendar release planning CLI；規則實作在 `scripts/lastfm_me/release_calendar.py`。
- `scripts/generate_calendar_release_charts.py`：calendar report CLI；bundle 實作在 `scripts/lastfm_me/calendar_reports.py`。
- `scripts/lastfm_me/manifests.py`：rolling / calendar 共用 manifest source commit 與 JSON 寫入 contract。
- `scripts/validate.py`：兩個 GitHub Actions workflow 共用的 compile + unittest 驗證入口。
- `.github/workflows/update-lastfm.yml`：每日資料抓取、滾動圖表產生與 `generated` 分支 commit。
- `.github/workflows/release-calendar-reports.yml`：週、月、季、半年、年日曆報告 release 建立流程。

Last.fm API 文件：<https://www.last.fm/api/show/user.getRecentTracks>

## 分支模型

`main` 是人類開發分支，只放程式、workflow、文件和穩定 README。每日自動更新不再 commit 到 `main`，避免 `data/scrobbles.jsonl`、`charts/*.svg` 和 README 更新時間造成開發時反覆 merge 或 rebase。

`generated` 是 machine-managed deployment/data branch，不是開發分支。功能 branch 不應從它分出、也不從它開 PR；source code 只由 `main` 單向產生輸出到 `generated`。它用來保存：

- `data/scrobbles.jsonl`
- `charts/*.svg`
- `charts/manifest.json`
- `periods/*.md`
- `README.md`，保留由 `scripts/generate_charts.py` 產生的總覽、Recap 與期間頁面連結

`main` 的 README 直接引用 `generated` 分支的總覽與 Recap SVG，並把圖片點擊目標明確設為同一分支的檔案頁；排行榜則使用 `https://github.com/minhung1126/lastfm-me/blob/generated/periods/...` 連到期間頁面，所以 README 本身不需要每日更新。期間頁面再以相對路徑讀取同一分支的 SVG，對 private repo 也能維持在 GitHub 的權限範圍內。

第一次切換到此模型時，請先從切換前仍含有資料與圖表的 commit 建立並推送 `generated` 分支，再合併移除 `main` 產物的變更：

```powershell
git fetch origin
git switch -c generated origin/main
git push -u origin generated
git switch main
```

`generated` 第一次可以先從 `main` 複製出來；每日 workflow 會在下一次更新時移除 source-only 檔案，只保留 `data/`、`charts/`、`periods/` 和 generated README。若 `generated` 分支尚不存在，兩個 workflow 的 checkout step 會失敗，這是刻意避免空資料覆蓋既有歷史。

## GitHub Secrets

在 repository settings 裡新增：

- `LASTFM_API_KEY`：Last.fm API key。
- `LASTFM_USERNAME`：要抓取的 Last.fm 使用者名稱。

`user.getRecentTracks` 不需要 OAuth session，但需要 API key。資料會被 commit 到 repo；如果 repo 是公開的，scrobble 歷史也會公開。

## 排程

Workflow 設定為每天 UTC `16:20` 執行，也就是台北時間 `00:20`。這樣圖表會以完整的昨日作為最新一天，不會把今天尚未完成的資料算進去。

也可以在 GitHub Actions 手動執行 workflow。手動執行時可調整：

- `backfill_days`：第一次沒有資料時，回填幾天；預設 `400`。
- `max_pages`：單次最多抓幾頁 Last.fm API；每頁最多 200 筆，預設 `100`，也就是約 20,000 筆。

其他環境變數：

- `LASTFM_ENRICH_MISSING_ALBUMS`：recent tracks 沒有 album 時，是否用 `track.getInfo` 補查；預設 `true`。
- `LASTFM_ALBUM_ENRICH_MAX`：每次最多補查幾首缺 album 的歌曲；預設 `200`。
- `LASTFM_FETCH_OVERLAP_HOURS`：每次從現有最新 scrobble 往前重抓幾小時；預設 `72`，也就是 3 天。

## Release 快照

日曆週期 release 由 `.github/workflows/release-calendar-reports.yml` 負責。這個 workflow 會在 `Update Last.fm rolling charts` 成功後自動執行，也可以手動執行。它不呼叫 Last.fm API、不修改 `data/scrobbles.jsonl`、不提交 `charts/`；它會 checkout `main` 取得最新程式，checkout `generated` 取得最新資料，執行 `scripts/plan_calendar_releases.py` 產生 release 計畫，再呼叫 `scripts/generate_calendar_release_charts.py --data generated/data/scrobbles.jsonl` 產生該區間專用圖表，最後用 GitHub CLI 建立 release 並直接上傳散的 SVG 與 manifest。

Python 腳本只負責日曆週期判斷、SVG 產生與打包，不會呼叫 GitHub API，也不會改變 `charts/*.svg` 的產生規則。

Release 使用日曆週期，不沿用 README 圖表的滑動天數時間窗。所有日期都以 `LASTFM_TIMEZONE` 指定的本地時區計算，預設 `Asia/Taipei`。每個 release 會附上每日播放、三張 Top 排行榜、10 張共用分析圖與 `manifest.json`，共 14 張 SVG。新 Release 說明會依 manifest 嵌入所有 SVG；高度超過 500 的圖表使用預設收合的 `<details>`，其餘直接顯示，避免頁面過長。既有 Release 維持不變。Release target 指向當下的 `generated` commit，讓 GitHub 自動提供的 source archive 對應同一份資料快照。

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
python scripts/fetch_lastfm.py --data ..\lastfm-me-generated\data\scrobbles.jsonl
python scripts/generate_charts.py --data ..\lastfm-me-generated\data\scrobbles.jsonl --charts-dir ..\lastfm-me-generated\charts --readme ..\lastfm-me-generated\README.md
```

期間頁面預設產生在 README 旁的 `periods/`，上述命令因此會同時更新 `..\lastfm-me-generated\periods\*.md`。若要改位置，可加上 `--pages-dir`。

其中 `..\lastfm-me-generated` 建議用獨立 worktree 建立，讓開發中的 `main` 不會被資料與 SVG 產物污染。建立前先將本地 `generated` fast-forward 到遠端，避免從過期資料開始產生圖表：

```powershell
git fetch origin generated
git switch generated
git merge --ff-only origin/generated
git switch main
git worktree add ..\lastfm-me-generated generated
```

若 `git merge --ff-only` 失敗，表示本地 `generated` 含有未推送或已分叉的 commit；請先保留或處理這些變更，不要直接覆蓋。

只檢查圖表產生流程，不連 Last.fm，並把輸出放到暫存目錄：

```powershell
python scripts/generate_charts.py --data ..\lastfm-me-generated\data\scrobbles.jsonl --charts-dir .tmp\charts --readme .tmp\README.md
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

## 曲長補查與估計聆聽時數

抓取程式預設以 `track.getInfo` 補齊缺少的曲長。優先使用 track MBID，找不到或沒有可用 metadata 時使用歌手＋曲名；專輯與曲長共用當次查詢結果，不因補查兩個欄位重複呼叫 API。若 MBID 回傳曲長但沒有專輯，仍可用歌手＋曲名補專輯並保留已取得的曲長。

- `LASTFM_ENRICH_MISSING_DURATIONS`：預設 `true`；CLI 可用 `--no-enrich-missing-durations` 停止額外曲長查詢。專輯補查已取得的曲長仍會保存。
- `LASTFM_DURATION_ENRICH_MAX`：每次最多額外查詢的不同歌曲數，預設 `200`；CLI 為 `--duration-enrich-max`。每首最多有 MBID 與名稱兩種嘗試，故此數字不是嚴格 HTTP 請求次數。
- 最新紀錄優先補查；同一歌曲的結果套用到多筆紀錄。成功曲長保存於 JSONL，下一次抓取和新 scrobble 可重用，不需要第三方 cache service。
- 曲長回傳 `0`／未知或明確 Track not found 會保存負向查詢狀態，30 天後才重新查詢；暫時性網路與 API 錯誤不保存成永久失敗。
- `--dry-run` 不寫資料，因而不保存新增曲長或負向快取。

JSONL 新增以下選用欄位，舊資料無需遷移，仍能正常產圖：

| 欄位 | 用途 |
| --- | --- |
| `duration_ms` | 正整數毫秒曲長；未知不寫 0 |
| `duration_source` | `track.getInfo` |
| `duration_lookup_status` | `ok`、`unavailable` 或 `track_not_found` |
| `duration_lookup_at` | UTC ISO 查詢時間；負向結果用於 30 天重新查詢 |

重抓資料不會以 0 或空曲長覆蓋已有正曲長。圖表顯示「估計聆聽時數」及曲長涵蓋率；未知曲長不補平均值，估計值不代表實際聽滿時間。所有補查使用現有 `LASTFM_API_KEY`，不新增 secret，也不把 API key 寫入資料檔。

只驗證產生流程時，仍可完全離線：

```bash
python scripts/validate.py
python scripts/generate_charts.py --data /path/to/scrobbles.jsonl --charts-dir .tmp/charts --readme .tmp/README.md
```

這會產生 38 張 SVG 與 7 個頁面；首頁有 8 張圖，年度故事位於 `.tmp/periods/recap.md`。詳細圖表規則見 [chart-design.md](chart-design.md)。

## 依賴

目前沒有第三方 Python 套件。CLI script 只負責參數與 orchestration；分析、SVG rendering、rolling/calendar report bundle 都由 `scripts/lastfm_me/` 內部 package 提供，降低 GitHub Actions 與本地執行的行為差異。

Recap 的單元測試也只使用標準函式庫：

```powershell
python -m unittest discover -s tests -v
```
