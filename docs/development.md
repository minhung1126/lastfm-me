# 開發與維護細節

這個 repo 用 GitHub Actions 定期呼叫 Last.fm API，將 recent tracks 累積成 `data/scrobbles.jsonl`，再由同一個 workflow 產生 `charts/` 裡的 SVG 圖表與 README 圖表區塊。

## 架構

- `scripts/fetch_lastfm.py`：呼叫 Last.fm `user.getRecentTracks`，抓取新 scrobble，去重後寫回 JSONL。
- `scripts/generate_charts.py`：讀取 JSONL，依本地日切分時間窗，產生排行榜與總覽 SVG。
- `data/scrobbles.jsonl`：長期保存的原始 scrobble 資料，一行一筆 JSON。
- `charts/`：每日產生的圖表檔案，建議直接追蹤在 Git 裡。
- `.github/workflows/update-lastfm.yml`：每日排程與手動觸發入口。

Last.fm API 文件：<https://www.last.fm/api/show/user.getRecentTracks>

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

## 資料格式

`data/scrobbles.jsonl` 每行是一筆 scrobble。主要欄位：

- `id`：由 timestamp、artist、track 產生的穩定去重 ID。
- `uts`：Last.fm 回傳的 UTC Unix timestamp。
- `played_at`：UTC ISO 時間。
- `artist`、`album`、`track`：顯示名稱。
- `artist_mbid`、`album_mbid`、`track_mbid`：Last.fm 回傳的 MusicBrainz ID，可能為空。
- `album_source`：`recenttracks` 代表 Last.fm recent tracks 原本就有 album；`track.getInfo` 代表由補查 metadata 得到。
- `url`：Last.fm track URL。
- `loved`：是否 loved。
- `image`：Last.fm 回傳的圖片 URL 陣列，可能為空。

## 去重與回填

每次抓取會從現有最新 scrobble 往前重疊 72 小時重新抓一次，避免 workflow 剛好失敗、連續中斷或 Last.fm 延遲時漏資料。寫入前會用 `id` 去重並排序；遇到同一筆 scrobble 時會合併資料，避免新抓回來的空 album metadata 覆蓋已補齊的欄位。

第一次執行預設回填 400 天，足以支援前 365 天圖表。若你的 400 天 scrobble 超過 `LASTFM_FETCH_MAX_PAGES * 200`，請手動提高 `max_pages` 再跑一次。

Last.fm `user.getRecentTracks` 只會回傳 scrobble 裡有的 album metadata；如果播放器或 scrobbler 沒送 album，這個欄位可能是空的。此 repo 預設會再呼叫 `track.getInfo`，用 artist/track 或 track MBID 補查專輯名稱。這是 Last.fm 的曲目 metadata，不一定等於當次播放來源的精確專輯版本。

## 依賴

目前沒有第三方 Python 套件。圖表由 `scripts/generate_charts.py` 直接輸出 SVG，降低 GitHub Actions 失敗面積。
