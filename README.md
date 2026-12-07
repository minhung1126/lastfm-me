# lastfm-me

從 Last.fm 抓取個人 scrobble 歷史紀錄並長期保存於 repository，建置成**黑膠典藏 × 編輯雜誌風格的靜態音樂歷史回顧網站**，並部署至 GitHub Pages。每日自動備份排程目前已停用，仍可透過 GitHub Actions 手動觸發更新。

線上回顧網站：<https://minhung1126.github.io/lastfm-me/>

## 網站體驗

- **章節式回顧特刊**：串起期間總覽、聆聽熱度、代表歌曲與專輯、歌手時代輪替與換季、資料庫初見新發現、上癮單曲、重逢／遺忘名單、一週音樂作息鐘與五個值得記住的日子，並提供全螢幕**故事回顧放映模式**。
- **互動編年史與時期切換**：隨時在全部保存歷史、近 7／30／90／365 天，以及每一個真實日曆年、季、月、週之間切換，並透過里程碑時間軸回顧歷史起點、整百／整千播放紀錄與單日巔峰。
- **深度檔案抽屜與播放日記**：點擊任何歌手、專輯、歌曲或日期，滑出側邊檔案檢視初遇日期、月度走勢與當日從早到晚的完整播放時間線。
- **零第三方依賴建置**：後端資料匯出維持純 Python 標準函式庫，前端採用原生 HTML / CSS / ES Modules，支援深色暖調黑膠與淺色紙本雙主題切換。

## 本地建置與預覽

先從 `generated` 分支取得保存的 `data/scrobbles.jsonl`（或自備 JSONL）：

```bash
git show origin/generated:data/scrobbles.jsonl > .tmp/scrobbles.jsonl
python3 scripts/build_site.py --data .tmp/scrobbles.jsonl --output .tmp/site
python3 -m http.server --directory .tmp/site 8000
```

接著用瀏覽器打開 `http://localhost:8000` 即可完整體驗。

## 文件與設計說明

- 開發架構、Last.fm 補查與 GitHub Pages 部署設定：[docs/development.md](docs/development.md)
- 回顧統計原則、時間窗與網站設計：[docs/site-design.md](docs/site-design.md)
