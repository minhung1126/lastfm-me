# lastfm-me

每日從 Last.fm 抓取 scrobble，累積在此 repository，並產生歌曲、專輯、歌手排行榜與總覽圖。每日更新成功後，另一個 workflow 會在週、月、季、半年、年結束時建立 GitHub Release 快照，並附上該日曆區間專用 SVG 圖表。

設定方式與 release 規則請看 [docs/development.md](docs/development.md)，圖表定義請看 [docs/chart-design.md](docs/chart-design.md)。

<!-- LASTFM-CHARTS:START -->
_更新時間：2026-08-06 01:55:06 (Asia/Taipei)_

## 總覽

![每日 scrobble 數](charts/daily-scrobbles-365d.svg)

![年度聽歌熱度](charts/calendar-heatmap-365d.svg)

![Top 歌手趨勢](charts/top-artists-trend-90d.svg)

## Recap 分析

![Recap 總覽](charts/recap-overview-365d.svg)

![Top 歌手冠軍爭奪戰](charts/artist-sprint-365d.svg)

![本期 vs 上期](charts/period-comparison-365d.svg)

![一週音樂作息](charts/weekly-listening-clock-365d.svg)

![五個值得記住的日子](charts/memorable-days-365d.svg)

![初見、重逢、長情](charts/listening-status-365d.svg)

![一首歌與你的關係](charts/track-relationship-365d.svg)

![重逢雷達](charts/reunion-radar-365d.svg)

![被遺忘的前期愛歌](charts/forgotten-favorites-365d.svg)

![歌手王朝](charts/artist-dynasty-365d.svg)

## 依期間查看

每頁集中同一期間的歌曲、專輯與歌手排行。

[昨日](periods/1d.md) · [前 7 天](periods/7d.md) · [前 14 天](periods/14d.md) · [前 30 天](periods/30d.md) · [前 90 天](periods/90d.md) · [前 365 天](periods/365d.md)

<!-- LASTFM-CHARTS:END -->
