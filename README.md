# lastfm-me

每日從 Last.fm 抓取 scrobble，累積在此 repository，並產生排行榜、總覽與 Recap 行為分析圖。每日更新成功後，另一個 workflow 會在週、月、季、半年、年結束時建立 GitHub Release 快照，並附上該日曆區間專用 SVG 圖表。

設定方式與 release 規則請看 [docs/development.md](docs/development.md)，圖表定義請看 [docs/chart-design.md](docs/chart-design.md)。

<!-- LASTFM-CHARTS:START -->
_圖表每日由 [generated](https://github.com/minhung1126/lastfm-me/tree/generated) 分支更新；產生時間記錄於 [manifest](https://github.com/minhung1126/lastfm-me/blob/generated/charts/manifest.json)。_

統計排除今天，以完整本地日計算；新發現僅代表保存資料中的首次出現。

## 近況總覽

[![聆聽總覽](https://github.com/minhung1126/lastfm-me/blob/generated/charts/recap-overview-30d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/recap-overview-30d.svg)

## 最近上癮

[![最近上癮的歌](https://github.com/minhung1126/lastfm-me/blob/generated/charts/obsessions-7d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/obsessions-7d.svg)

## 新發現

[![新發現](https://github.com/minhung1126/lastfm-me/blob/generated/charts/discoveries-30d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/discoveries-30d.svg)

## 歌手換季

[![我的音樂換季了嗎？](https://github.com/minhung1126/lastfm-me/blob/generated/charts/artist-shift-30d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/artist-shift-30d.svg)

## 聆聽節奏

[![一週音樂作息](https://github.com/minhung1126/lastfm-me/blob/generated/charts/weekly-listening-clock-30d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/weekly-listening-clock-30d.svg)

[![每日播放量](https://github.com/minhung1126/lastfm-me/blob/generated/charts/daily-scrobbles-30d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/daily-scrobbles-30d.svg)

## 歌曲生命線

[![一首歌的生命線](https://github.com/minhung1126/lastfm-me/blob/generated/charts/track-lifelines-90d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/track-lifelines-90d.svg)

## 回來了／好久沒聽

[![回來了／好久沒聽](https://github.com/minhung1126/lastfm-me/blob/generated/charts/rediscovery-90d.svg?raw=1)](https://github.com/minhung1126/lastfm-me/blob/generated/charts/rediscovery-90d.svg)

## 排行榜

歌曲、專輯與歌手排行榜集中在期間頁面。

**主要期間：** [前 7 天](https://github.com/minhung1126/lastfm-me/blob/generated/periods/7d.md) · [前 30 天](https://github.com/minhung1126/lastfm-me/blob/generated/periods/30d.md) · [前 90 天](https://github.com/minhung1126/lastfm-me/blob/generated/periods/90d.md)

**更多期間：** [昨日](https://github.com/minhung1126/lastfm-me/blob/generated/periods/1d.md) · [前 14 天](https://github.com/minhung1126/lastfm-me/blob/generated/periods/14d.md) · [前 365 天](https://github.com/minhung1126/lastfm-me/blob/generated/periods/365d.md)

[完整音樂回顧：年度熱度、歌手時間線與音樂故事](https://github.com/minhung1126/lastfm-me/blob/generated/periods/recap.md)

<!-- LASTFM-CHARTS:END -->
