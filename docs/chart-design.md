# 圖表意義與設計

所有圖表都以 scrobble 次數為單位，也就是「播放紀錄筆數」。同一首歌重複播放會重複計算。

## 時間窗定義

圖表使用 `LASTFM_TIMEZONE` 指定的本地時區，預設 `Asia/Taipei`。每日 workflow 在台北時間 00:20 執行，所以統計時間窗都排除今天，只看已完成日期。

README 裡的圖表時間窗是滑動天數，例如前 7 天、前 30 天、前 365 天；這些 SVG 由 `generated` 分支追蹤，`main` 的 README 只引用該分支的 raw URL。GitHub Release 快照則使用日曆週期，例如週日到週六、自然月、自然季。兩者用途不同，不共用檔名或統計變數。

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

## 總覽圖

`daily-scrobbles-365d.svg`：每日播放量折線圖。用來看長期聽歌密度、休息日、爆量日。

`calendar-heatmap-365d.svg`：GitHub-style 年度熱度圖。用顏色深淺快速看出哪幾天聽得特別多。

`top-artists-trend-90d.svg`：前 90 天 Top 歌手趨勢。先找出 90 天內播放最多的前 8 位歌手，再用每 7 天一組的折線表示口味變化。

## 檔名規則

- `charts/top-tracks-1d.svg`
- `charts/top-tracks-7d.svg`
- `charts/top-albums-30d.svg`
- `charts/top-artists-365d.svg`
- `charts/daily-scrobbles-365d.svg`
- `charts/calendar-heatmap-365d.svg`
- `charts/top-artists-trend-90d.svg`

`generated` 分支的 `charts/manifest.json` 會記錄產生時間、時區、資料筆數和圖表清單，方便之後接其他頁面或工具。

## Release 專用圖表

日曆週期 release 的圖表由 `scripts/generate_calendar_release_charts.py` 在 workflow 裡讀取 `generated` 分支資料後即時產生，直接以散檔 release assets 上傳，不追蹤在 `main` 裡。每個 release 固定包含：

- `daily-scrobbles.svg`：該日曆區間每天的播放量。
- `top-tracks.svg`：該日曆區間 Top 歌曲。
- `top-albums.svg`：該日曆區間 Top 專輯。
- `top-artists.svg`：該日曆區間 Top 歌手。
- `manifest.json`：區間、時區、資料筆數與圖表清單。

README 圖表與 release 專用圖表共用 `scripts/generate_charts.py` 裡的日期區間渲染函式。README 仍用滑動天數視窗；release 則把日曆週期的起訖日傳入同一套函式。
