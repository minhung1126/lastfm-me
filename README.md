# lastfm-me

每日從 Last.fm 抓取 scrobble，累積在此 repository，並產生排行榜、總覽與 Recap 行為分析圖。每日更新成功後，另一個 workflow 會在週、月、季、半年、年結束時建立 GitHub Release 快照，並附上該日曆區間專用 SVG 圖表。

設定方式與 release 規則請看 [docs/development.md](docs/development.md)，圖表定義請看 [docs/chart-design.md](docs/chart-design.md)。

<!-- LASTFM-CHARTS:START -->
_圖表每日由 [generated](https://github.com/minhung1126/lastfm-me/tree/generated) 分支更新；產生時間記錄於 [manifest](https://github.com/minhung1126/lastfm-me/blob/generated/charts/manifest.json)。_

## 這一年

先看年度摘要，再看和上一個同長度期間相比發生了什麼變化。

[![Recap 總覽](https://github.com/minhung1126/lastfm-me/blob/generated/charts/recap-overview-365d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/recap-overview-365d.svg)

[![本期 vs 上期](https://github.com/minhung1126/lastfm-me/blob/generated/charts/period-comparison-365d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/period-comparison-365d.svg)

## 聆聽節奏

[![每日 scrobble 數](https://github.com/minhung1126/lastfm-me/blob/generated/charts/daily-scrobbles-365d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/daily-scrobbles-365d.svg)

[![年度聽歌熱度](https://github.com/minhung1126/lastfm-me/blob/generated/charts/calendar-heatmap-365d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/calendar-heatmap-365d.svg)

[![一週音樂作息](https://github.com/minhung1126/lastfm-me/blob/generated/charts/weekly-listening-clock-365d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/weekly-listening-clock-365d.svg)

## 音樂故事

[![Top 歌手趨勢](https://github.com/minhung1126/lastfm-me/blob/generated/charts/top-artists-trend-90d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/top-artists-trend-90d.svg)

[![Top 歌手冠軍爭奪戰](https://github.com/minhung1126/lastfm-me/blob/generated/charts/artist-sprint-365d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/artist-sprint-365d.svg)

[![歌手王朝](https://github.com/minhung1126/lastfm-me/blob/generated/charts/artist-dynasty-365d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/artist-dynasty-365d.svg)

[![五個值得記住的日子](https://github.com/minhung1126/lastfm-me/blob/generated/charts/memorable-days-365d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/memorable-days-365d.svg)

[![初見、重逢、長情](https://github.com/minhung1126/lastfm-me/blob/generated/charts/listening-status-365d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/listening-status-365d.svg)

[![一首歌與你的關係](https://github.com/minhung1126/lastfm-me/blob/generated/charts/track-relationship-365d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/track-relationship-365d.svg)

[![重逢雷達](https://github.com/minhung1126/lastfm-me/blob/generated/charts/reunion-radar-365d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/reunion-radar-365d.svg)

[![被遺忘的前期愛歌](https://github.com/minhung1126/lastfm-me/blob/generated/charts/forgotten-favorites-365d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/forgotten-favorites-365d.svg)

## 排行榜

歌曲、專輯與歌手排行榜集中在期間頁面；主要入口保留最近、月尺度與長期三種視角。

**主要期間：** [前 7 天](https://github.com/minhung1126/lastfm-me/blob/generated/periods/7d.md) · [前 30 天](https://github.com/minhung1126/lastfm-me/blob/generated/periods/30d.md) · [前 365 天](https://github.com/minhung1126/lastfm-me/blob/generated/periods/365d.md)

**更多期間：** [昨日](https://github.com/minhung1126/lastfm-me/blob/generated/periods/1d.md) · [前 14 天](https://github.com/minhung1126/lastfm-me/blob/generated/periods/14d.md) · [前 90 天](https://github.com/minhung1126/lastfm-me/blob/generated/periods/90d.md)

<!-- LASTFM-CHARTS:END -->
