# 開發與維護細節

這個 repo 透過 GitHub Actions 呼叫 Last.fm API，將 recent tracks 累積到 `generated` 分支的 `data/scrobbles.jsonl`，再由 `scripts/build_site.py` 建置靜態音樂歷史回顧網站輸出至 `generated` 分支的 `site/`，並部署到 GitHub Pages（每日自動排程備份已停用，目前僅保留手動觸發）。`main` 分支保留程式、靜態網站原始碼（`web/`）、workflow、文件與穩定 README。

## 架構

- `scripts/fetch_lastfm.py`：薄 CLI / orchestration 入口。
- `scripts/lastfm_me/lastfm_client.py`：Last.fm HTTP、retry、recent tracks pagination 與 raw track normalization。
- `scripts/lastfm_me/enrichment.py`：缺失 album 與曲長的 `track.getInfo` lookup、cache 與持久化失敗狀態。
- `scripts/lastfm_me/sync.py`：backfill/overlap window 與 fetched/existing merge orchestration。
- `scripts/lastfm_me/scrobbles.py`：scrobble ID、metadata merge、名稱正規化與 artist/album/track key。
- `scripts/lastfm_me/storage.py`：JSONL 讀寫與 deterministic ordering。
- `scripts/lastfm_me/periods.py`：timezone、本地日期與期間過濾工具。
- `scripts/lastfm_me/analysis/`：`rankings.py`、`insights.py`、`recap.py` 純分析輔助模組。
- `scripts/lastfm_me/manifests.py`：靜態網站建置 manifest contract。
- `scripts/lastfm_me/site_builder.py`：詞典編碼 `data/history.json` 匯出、日曆章節摘要、里程碑計算與靜態資產打包。
- `scripts/build_site.py`：靜態網站建置 CLI 入口。
- `scripts/validate.py`：GitHub Actions workflow 共用的 compile + unittest 驗證入口。
- `web/`：零第三方依賴原生前端（`index.html`、`styles/`、`js/`、`assets/`）。
- `data/scrobbles.jsonl`：長期保存的原始 scrobble 資料，一行一筆 JSON；由 `generated` 分支追蹤。
- `site/`：建置完成的靜態網站與 `data/history.json`；由 `generated` 分支追蹤，並透過 GitHub Pages 部署。
- `.github/workflows/update-lastfm.yml`：手動觸發（`workflow_dispatch`）的資料抓取、靜態網站建置、`generated` 分支 commit 與 GitHub Pages 部署（每日自動排程已停用）。
- `.github/workflows/deploy-site.yml`：當 `main` 分支的 `web/**` 或 `scripts/**` 更新時，自動使用 `generated` 最新資料重新建置並部署 GitHub Pages。

Last.fm API 文件：<https://www.last.fm/api/show/user.getRecentTracks>

## 分支模型與 GitHub Pages 設定

`main` 是人類開發分支，只放程式、前端原始碼、workflow、文件和穩定 README。資料更新不再 commit 到 `main`，避免 `data/scrobbles.jsonl` 與靜態網站產物造成開發時反覆 merge 或 rebase。

`generated` 是 machine-managed deployment/data branch，不是開發分支。功能 branch 不應從它分出、也不從它開 PR；source code 只由 `main` 單向產生輸出到 `generated`。它用來保存：

- `data/scrobbles.jsonl`
- `site/`（含 `index.html`、`styles/`、`js/`、`assets/`、`data/history.json`、`manifest.json`、`.nojekyll`）
- `README.md`

### 啟用 GitHub Pages

兩個 workflow 皆採用官方 `actions/deploy-pages@v4` 部署（不依賴分支直接託管，因此不需將 Pages 指向 `main`）：

1. 進入 GitHub repository **Settings → Pages**。
2. 在 **Build and deployment → Source** 選擇 **GitHub Actions**。
3. 手動執行一次 `Update Last.fm data and deploy site` 或 `Deploy static site to GitHub Pages` workflow 後，網站即會上線至 `https://minhung1126.github.io/lastfm-me/`。

## GitHub Secrets

在 repository settings 裡新增：

- `LASTFM_API_KEY`：Last.fm API key。
- `LASTFM_USERNAME`：要抓取的 Last.fm 使用者名稱。

`user.getRecentTracks` 不需要 OAuth session，但需要 API key。資料會被 commit 到 `generated` 分支與靜態網站 `data/history.json`；如果 repo 或 GitHub Pages 網站是公開的，scrobble 歷史也會公開。

## 觸發方式與環境變數

`Update Last.fm data and deploy site` 的每日自動排程（原為每天 UTC `16:20`／台北時間 `00:20`）目前已停用，僅保留 `workflow_dispatch` 手動觸發。

手動執行 `Update Last.fm data and deploy site` 時可調整：

- `backfill_days`：第一次沒有資料時，回填幾天；預設 `400`。
- `max_pages`：單次最多抓幾頁 Last.fm API；每頁最多 200 筆，預設 `100`，也就是約 20,000 筆。

其他環境變數：

- `LASTFM_ENRICH_MISSING_ALBUMS`：recent tracks 沒有 album 時，是否用 `track.getInfo` 補查；預設 `true`。
- `LASTFM_ALBUM_ENRICH_MAX`：每次最多補查幾首缺 album 的歌曲；預設 `200`。
- `LASTFM_ENRICH_MISSING_DURATIONS`：是否補查曲長；預設 `true`。
- `LASTFM_DURATION_ENRICH_MAX`：每次最多額外補查幾首缺曲長的歌曲；預設 `200`。
- `LASTFM_FETCH_OVERLAP_HOURS`：每次從現有最新 scrobble 往前重抓幾小時；預設 `72`，也就是 3 天。

## 本地開發與預覽

建置並本地預覽靜態網站（完全離線，不連 Last.fm，不修改 `main` 追蹤檔）：

```bash
python3 scripts/validate.py
git show origin/generated:data/scrobbles.jsonl > .tmp/scrobbles.jsonl
python3 scripts/build_site.py --data .tmp/scrobbles.jsonl --output .tmp/site --username minhung1126
python3 -m http.server --directory .tmp/site 8000
```

若想連同抓取與更新 `generated` worktree：

```bash
git fetch origin generated
git switch generated
git merge --ff-only origin/generated
git switch main
git worktree add ../lastfm-me-generated generated

export LASTFM_API_KEY="..."
export LASTFM_USERNAME="..."
export LASTFM_TIMEZONE="Asia/Taipei"
python3 scripts/fetch_lastfm.py --data ../lastfm-me-generated/data/scrobbles.jsonl
python3 scripts/build_site.py \
  --data ../lastfm-me-generated/data/scrobbles.jsonl \
  --output ../lastfm-me-generated/site \
  --web-dir web \
  --username "$LASTFM_USERNAME"
```

如果 `data/scrobbles.jsonl` 還沒有資料，網站仍可建置並顯示空資料提示畫面。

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

第一次執行預設回填 400 天；若超過 `LASTFM_FETCH_MAX_PAGES * 200`，請手動提高 `max_pages` 再跑一次。

Last.fm `user.getRecentTracks` 只會回傳 scrobble 裡有的 album metadata；如果播放器或 scrobbler 沒送 album，這個欄位可能是空的。此 repo 預設會再呼叫 `track.getInfo`，用 artist/track 或 track MBID 補查專輯名稱。這是 Last.fm 的曲目 metadata，不一定等於當次播放來源的精確專輯版本。

如果 `track.getInfo` 明確回傳 API error 6（Track not found），抓取程式會在該筆資料寫入 `album_lookup_status: "track_not_found"`，後續執行不再反覆補查；若之後 recent tracks 本身帶回 album，這個失敗標記會自動清除。

## 曲長補查與估計聆聽時數

抓取程式預設以 `track.getInfo` 補齊缺少的曲長。優先使用 track MBID，找不到或沒有可用 metadata 時使用歌手＋曲名；專輯與曲長共用當次查詢結果，不因補查兩個欄位重複呼叫 API。若 MBID 回傳曲長但沒有專輯，仍可用歌手＋曲名補專輯並保留已取得的曲長。

- `LASTFM_ENRICH_MISSING_DURATIONS`：預設 `true`；CLI 可用 `--no-enrich-missing-durations` 停止額外曲長查詢。專輯補查已取得的曲長仍會保存。
- `LASTFM_DURATION_ENRICH_MAX`：每次最多額外查詢的不同歌曲數，預設 `200`；CLI 為 `--duration-enrich-max`。
- 最新紀錄優先補查；同一歌曲的結果套用到多筆紀錄。成功曲長保存於 JSONL，下一次抓取和新 scrobble 可重用。
- 曲長回傳 `0`／未知或明確 Track not found 會保存負向查詢狀態，30 天後才重新查詢；暫時性網路與 API 錯誤不保存成永久失敗。
- `--dry-run` 不寫資料，因而不保存新增曲長或負向快取。

JSONL 選用欄位：

| 欄位 | 用途 |
| --- | --- |
| `duration_ms` | 正整數毫秒曲長；未知不寫 0 |
| `duration_source` | `track.getInfo` |
| `duration_lookup_status` | `ok`、`unavailable` 或 `track_not_found` |
| `duration_lookup_at` | UTC ISO 查詢時間；負向結果用於 30 天重新查詢 |

重抓資料不會以 0 或空曲長覆蓋已有正曲長。網站顯示「估計聆聽時數」及曲長涵蓋率；未知曲長不補平均值，估計值不代表實際聽滿時間。

## 依賴

目前刻意不使用任何第三方 Python 或前端套件（零 `pip`、零 Node.js build step）。所有分析與驗證僅使用 Python 3 標準函式庫與瀏覽器原生 ES Modules：

```bash
python3 scripts/validate.py
```
