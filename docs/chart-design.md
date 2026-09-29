# 圖表意義與設計

所有圖表都以 scrobble 次數為單位，也就是「播放紀錄筆數」。同一首歌重複播放會重複計算。

## 時間窗定義

圖表使用 `LASTFM_TIMEZONE` 指定的本地時區，預設 `Asia/Taipei`。每日 workflow 在台北時間 00:20 執行，所以統計時間窗都排除今天，只看已完成日期。

README 裡的圖表時間窗是滑動天數；完整保留昨日、7、14、30、90、365 天六種期間，但首頁只把 7、30、365 天列為主要排行榜入口，1、14、90 天放在「更多期間」。這些 SVG 與 `periods/*.md` 由 `generated` 分支追蹤。`main` 的 README 以「這一年 → 聆聽節奏 → 音樂故事 → 排行榜」呈現，不再把所有分析圖視為同一層級。GitHub Release 快照使用日曆週期，例如週日到週六、自然月、自然季。兩者用途不同，不共用檔名或統計變數。

- `昨日`：昨天 00:00 到今天 00:00 前。
- `前 7 天`：從 7 天前 00:00 到今天 00:00 前。
- `前 14 天`、`前 30 天`、`前 90 天`、`前 365 天`：同樣用完整本地日往回計算。

## Top 排行榜

固定輸出 18 張排行榜：

- 期間：昨日、前 7 天、前 14 天、前 30 天、前 90 天、前 365 天。
- 類型：歌曲、專輯、歌手。

排行榜使用橫向長條圖，因為歌曲、專輯與歌手名稱通常偏長，橫向閱讀比直條圖更穩定。長條越長代表該時間窗內 scrobble 次數越多。

Top N 設計：

- 昨日：Top 10。
- 前 7 天、前 14 天：Top 15。
- 前 30 天：Top 20。
- 前 90 天、前 365 天：Top 25 / Top 30。

歌曲以 `track - artist` 聚合，專輯以 `album - artist` 聚合，歌手以 `artist` 聚合。沒有 album 欄位的 scrobble 不會進入專輯榜，避免出現大量沒有意義的未知專輯。專輯榜會在副標示出可排名播放數與總播放數，方便分辨「沒有播放」和「有播放但沒有可用專輯資料」。

如果 recent tracks 沒有 album，抓取程式會嘗試用 Last.fm `track.getInfo` 補查。補查成功的專輯適合做趨勢統計，但它代表 Last.fm 對該曲目的 canonical metadata，不一定能分辨單曲、EP、專輯版、精選輯等不同來源。

## README 敘事層級

README 不再以「總覽 / Recap」兩大區塊平鋪全部圖表，而依閱讀目的分成四層：

1. **這一年**：`recap-overview-365d.svg` 與本期/上期比較，先回答整體最常聽什麼、這段期間有多活躍。
2. **聆聽節奏**：每日播放折線、年度 heatmap 與一週音樂作息，回答「什麼時候在聽」。
3. **音樂故事**：歌手時間線、值得記住的日子、初見/重逢/長情、歌曲關係、重逢雷達與被遺忘的前期愛歌。
4. **排行榜**：連到期間頁面；7 / 30 / 365 天為主要入口，其他期間仍保留。

`top-artists-trend-90d.svg` 仍會產生並保留在 manifest，作為較純粹的 90 天趨勢圖，但首頁改用資訊更完整的 `artist-timeline-365d.svg`。

## Recap 分析

Recap 是額外的分析層，不取代原本 1、7、14、30、90、365 天排行榜，也不改變週、月、季、半年、年的日曆邊界。README 固定顯示前 365 天；日曆 release 則使用該 release 原本的精確起訖日。

區間內的時間分箱會自動調整：14 天以下按日、120 天以下每 7 天、較長區間按月。分箱只影響圖形呈現，不會擴張或縮短統計期間。

- `recap-overview-365d.svg`：年度 Hero。優先顯示 Top Artist / Track / Album，再補總播放、活躍日、重播率、最忙碌日、資料多樣性與最長連續活躍日。
- `artist-timeline-365d.svg`：合併舊 Artist Sprint 與 Artist Dynasty；同時呈現每個分箱的冠軍色帶、期間 Top 5 的排名線、冠軍期數與最長連霸。
- `period-comparison-365d.svg`：本期與緊接在前、相同長度區間的比較。若舊資料尚未保存完整，仍只依可見資料計算並明確標示。
- `weekly-listening-clock-365d.svg`：星期與本地小時組成的 7×24 熱度圖。
- `memorable-days-365d.svg`：以固定規則選出播放最多、最專一、探索最多、專輯沉浸與久別重逢日；同一天可能獲得多個稱號。
- `listening-status-365d.svg`：將播放分成資料庫初見、相隔至少 90 天重逢、近期熟客。初見不代表人生第一次聽到。
- `track-relationship-365d.svg`：以前 24 首歌曲的播放次數與活躍日數呈現短暫熱戀、長期陪伴、偶然想起與穩定熟客。
- `reunion-radar-365d.svg`：列出本期回歸、且能在保存資料中找到至少相隔 14 天前次播放的歌曲。
- `forgotten-favorites-365d.svg`：從期間前段 Top 20 找出最近四分之一期間未再播放的歌曲；365 天圖的最近區段約為 90 天。

日曆 release 使用相同檔名但不含 `-365d` 後綴，例如 `recap-overview.svg`。所有演算法只使用已保存的 scrobble，不會把播放筆數推估為聆聽分鐘。

## 檔名規則

每個滑動時間窗有一個 Markdown 入口：`periods/1d.md`、`periods/7d.md`、`periods/14d.md`、`periods/30d.md`、`periods/90d.md`、`periods/365d.md`。每頁只集中該期間的歌曲、專輯與歌手排行；總覽、歌手趨勢與 Recap 留在 README。

- `charts/top-tracks-1d.svg`
- `charts/top-tracks-7d.svg`
- `charts/top-albums-30d.svg`
- `charts/top-artists-365d.svg`
- `charts/daily-scrobbles-365d.svg`
- `charts/calendar-heatmap-365d.svg`
- `charts/top-artists-trend-90d.svg`

`generated` 分支的 `charts/manifest.json` 會記錄產生時間、時區、資料筆數和圖表清單，方便之後接其他頁面或工具。

## Release 專用圖表

日曆週期 release 的圖表由 `scripts/generate_calendar_release_charts.py` 在 workflow 裡讀取 `generated` 分支資料後即時產生，直接以散檔 release assets 上傳，不追蹤在 `main` 裡。每個 release 固定包含 13 張 SVG：

- `daily-scrobbles.svg`：該日曆區間每天的播放量。
- `top-tracks.svg`：該日曆區間 Top 歌曲。
- `top-albums.svg`：該日曆區間 Top 專輯。
- `top-artists.svg`：該日曆區間 Top 歌手。
- 9 張無 `-365d` 後綴的 Recap 圖表，其中 `artist-timeline.svg` 取代舊的 Sprint + Dynasty 兩張圖。
- `manifest.json`：區間、時區、資料筆數與圖表清單。

排行榜與每日播放圖共用 `scripts/generate_charts.py` 的日期區間渲染函式；Recap 圖表共用 `scripts/recap_charts.py`。README 仍用滑動天數視窗；release 則把日曆週期的起訖日原樣傳入。


## Generated branch 的角色

`generated` 是 machine-managed deployment/data branch，不是開發分支。它保存最新 scrobble 資料、rolling SVG、period pages 與 generated README；功能開發永遠從 `main`（或正常 feature branch）進行，再由 workflow 單向更新 `generated`。

當 chart catalog 淘汰檔名時，rolling generation 會主動刪除已知 obsolete SVG，避免 `generated` 長期殘留已不在 manifest / README 的舊報表。
