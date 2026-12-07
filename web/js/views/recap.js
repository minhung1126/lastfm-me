import {
  esc,
  formatHours,
  formatNumber,
  renderArtwork,
  renderVinylShowcase,
} from "../ui.js";
import { computePeriodReport, weekdayLabel } from "../analytics.js";
import {
  renderArtistShift,
  renderArtistTimeline,
  renderCalendarHeatmap,
  renderDailyChart,
  renderListeningClock,
  renderTrackLifelines,
  renderTrackRelationship,
} from "../charts.js";

function renderDeltaText(overview) {
  if (!overview.canCompare) {
    return "保存紀錄起點晚於上期比較起點，暫不比較";
  }
  if (overview.prevScrobbles === 0) {
    return `上期 0 次，百分比不適用（${overview.delta >= 0 ? "+" : ""}${formatNumber(overview.delta)} 次）`;
  }
  const sign = overview.delta > 0 ? "+" : "";
  const pct = overview.deltaPct !== null ? `${sign}${overview.deltaPct.toFixed(1)}%` : "";
  return `較上期 ${sign}${formatNumber(overview.delta)} 次（${pct}）`;
}

function renderRankListHtml(ctx, items, kind, limit = 8) {
  const sliced = items.slice(0, limit);
  if (!sliced.length) {
    return `<div class="empty-state">這個期間沒有可排名的項目。</div>`;
  }
  const maxPlays = Math.max(1, sliced[0].plays);
  return `
    <div class="rank-list">
      ${sliced
        .map((item, idx) => {
          const rankClass = idx < 3 ? `is-top${idx + 1}` : "";
          const pct = Math.max(4, Math.round((item.plays * 100) / maxPlays));
          let title = "";
          let sub = "";
          let image = "";
          let seed = "";

          if (kind === "track") {
            const tr = ctx.tracks[item.id];
            const ar = ctx.artists[tr.artist_id];
            const al = tr.album_id >= 0 ? ctx.albums[tr.album_id] : null;
            title = tr.name;
            sub = al ? `${ar.name} · ${al.name}` : ar.name;
            image = tr.image;
            seed = tr.key;
          } else if (kind === "album") {
            const al = ctx.albums[item.id];
            const ar = ctx.artists[al.artist_id];
            title = al.name;
            sub = ar.name;
            image = al.image;
            seed = al.key;
          } else {
            const ar = ctx.artists[item.id];
            title = ar.name;
            sub = `${item.activeDays} 個活躍日 · ${ar.track_count} 首歌曲`;
            image = ar.image;
            seed = ar.key;
          }

          return `
            <button type="button" class="rank-row ${rankClass}" data-open-kind="${kind}" data-open-id="${item.id}">
              <span class="rank-num">${String(idx + 1).padStart(2, "0")}</span>
              ${renderArtwork(image, title, seed, "artwork-sm")}
              <span class="rank-main">
                <div class="rank-title">${esc(title)}</div>
                <div class="rank-sub">${esc(sub)}</div>
                <div class="rank-bar-track"><div class="rank-bar-fill" style="width:${pct}%"></div></div>
              </span>
              <span class="rank-count">${formatNumber(item.plays)} 次</span>
            </button>
          `;
        })
        .join("")}
    </div>
  `;
}

export function renderRecapView(container, ctx, period, actions) {
  if (!ctx.hasData) {
    container.innerHTML = `
      <section class="hero-editorial">
        <div>
          <div class="hero-eyebrow">ARCHIVE EMPTY</div>
          <h1 class="hero-title">尚未收到任何聆聽紀錄</h1>
          <p class="hero-narrative">執行 Last.fm 資料抓取並累積至少一個完整本地日的播放紀錄後，這裡就會自動為你編排成章節式音樂歷史回顧。</p>
        </div>
      </section>
    `;
    return;
  }

  const report = computePeriodReport(ctx, period);
  const { overview, persona, narrative, rankings } = report;
  const topArtist = rankings.artists[0] ? ctx.artists[rankings.artists[0].id] : null;
  const topTrack = rankings.tracks[0] ? ctx.tracks[rankings.tracks[0].id] : null;
  const topAlbum = rankings.albums[0] ? ctx.albums[rankings.albums[0].id] : null;

  const heroImage = (topTrack && topTrack.image) || (topAlbum && topAlbum.image) || (topArtist && topArtist.image) || "";
  const heroVisualLabel = (topTrack && topTrack.name) || (topArtist && topArtist.name) || period.label;
  const heroVisualSeed = (topTrack && topTrack.key) || period.id;

  const hoursText = overview.durationCovered > 0 ? `${formatHours(overview.hours)} hr` : "尚無曲長資料";
  const coverageText =
    overview.durationCovered > 0
      ? `涵蓋率 ${overview.durationCoveragePct.toFixed(1)}%（${formatNumber(overview.durationCovered)}/${formatNumber(overview.scrobbles)}）`
      : "未取得曲長時不補平均值";

  const statusTotal = Math.max(1, overview.scrobbles);
  const firstPct = Math.round((overview.status.first * 100) / statusTotal);
  const reunionPct = Math.round((overview.status.reunion * 100) / statusTotal);
  const familiarPct = Math.max(0, 100 - firstPct - reunionPct);

  container.innerHTML = `
    <section class="hero-editorial">
      <div>
        <div class="hero-eyebrow">
          <span>${esc(period.subtitle)}</span>
          <span class="badge badge-gold">${esc(persona.tag)}</span>
          ${period.complete ? "" : `<span class="badge badge-accent">進行中區間</span>`}
        </div>
        <h1 class="hero-title">${esc(period.label)}回顧特刊</h1>
        <p class="hero-narrative">${esc(narrative)}</p>
        <div class="hero-actions">
          <button type="button" class="btn btn-story" data-action="launch-story">
            <span aria-hidden="true">▶</span> 播放故事回顧
          </button>
          <a class="btn" href="#/charts/${esc(period.id)}">查看完整排行榜</a>
          <a class="btn btn-ghost" href="#/chronicle">切換至編年史</a>
        </div>
      </div>

      <div class="hero-right">
        ${renderVinylShowcase(heroImage, heroVisualLabel, heroVisualSeed)}
        <div class="hero-vinyl-caption">
          ${
            topTrack && topArtist
              ? `本期主打：<button type="button" class="link-btn" data-open-kind="track" data-open-id="${topTrack.id}">${esc(topTrack.name)}</button> · <button type="button" class="link-btn" data-open-kind="artist" data-open-id="${topArtist.id}">${esc(topArtist.name)}</button>`
              : "點擊任一歌手、專輯、曲目或日期深入檢視"
          }
        </div>
      </div>
    </section>

    <section class="stat-strip" aria-label="本期關鍵指標">
      <div class="stat-card">
        <span class="stat-label">總播放次數</span>
        <span class="stat-value">${formatNumber(overview.scrobbles)}</span>
        <span class="stat-sub">${esc(renderDeltaText(overview))}</span>
      </div>
      <div class="stat-card">
        <span class="stat-label">估計聆聽時數</span>
        <span class="stat-value">${esc(hoursText)}</span>
        <span class="stat-sub">${esc(coverageText)}</span>
      </div>
      <div class="stat-card">
        <span class="stat-label">活躍日 / 連續紀錄</span>
        <span class="stat-value">${overview.activeDays} 天</span>
        <span class="stat-sub">日均 ${overview.dailyAverage.toFixed(1)} 首 · 最長連聽 ${overview.longestStreak} 天</span>
      </div>
      <div class="stat-card">
        <span class="stat-label">探索規模</span>
        <span class="stat-value">${formatNumber(overview.artists)} 歌手</span>
        <span class="stat-sub">${formatNumber(overview.albums)} 專輯 · ${formatNumber(overview.tracks)} 歌曲</span>
      </div>
      <div class="stat-card">
        <span class="stat-label">重播率 / 組成</span>
        <span class="stat-value">${overview.replayRate}%</span>
        <span class="stat-sub">初見 ${firstPct}% · 重逢 ${reunionPct}% · 熟客 ${familiarPct}%</span>
      </div>
    </section>

    <!-- Chapter 1: Rhythms & Heatmap -->
    <section class="chapter-section">
      <div class="chapter-head">
        <div class="chapter-title-wrap">
          <span class="chapter-index">01 / RHYTHMS</span>
          <h2 class="chapter-title">時間的紋理與每日起伏</h2>
        </div>
        <p class="chapter-lead">滑鼠移動查看每日代表曲，點擊任一有紀錄的方格或曲線可直接翻開當日播放日記。</p>
      </div>
      <div class="grid-2">
        <div class="panel">
          <div class="panel-head">
            <h3 class="panel-title">聆聽日曆熱度圖</h3>
            <span class="panel-sub">${overview.activeDays} / ${overview.visibleDays} 可見日有播放</span>
          </div>
          <div class="svg-host" id="chart-heatmap"></div>
        </div>
        <div class="panel">
          <div class="panel-head">
            <h3 class="panel-title">每日播放走勢</h3>
            <span class="panel-sub">已排除尚未結束的今天</span>
          </div>
          <div class="svg-host" id="chart-daily"></div>
        </div>
      </div>
    </section>

    <!-- Chapter 2: Headliners & Top Lists -->
    <section class="chapter-section">
      <div class="chapter-head">
        <div class="chapter-title-wrap">
          <span class="chapter-index">02 / HEADLINERS</span>
          <h2 class="chapter-title">代表聲音與高頻陣容</h2>
        </div>
        <p class="chapter-lead">點擊任一項目打開完整深度檔案：包含初遇日期、月度走勢與全部歷史播放足跡。</p>
      </div>
      <div class="grid-3" style="margin-bottom:1.15rem">
        ${
          topArtist
            ? `<button type="button" class="spotlight-card" data-open-kind="artist" data-open-id="${topArtist.id}">
                ${renderArtwork(topArtist.image, topArtist.name, topArtist.key, "artwork-lg")}
                <div>
                  <div class="spotlight-kicker">#1 本期歌手</div>
                  <div class="spotlight-name">${esc(topArtist.name)}</div>
                  <div class="spotlight-meta">${formatNumber(rankings.artists[0].plays)} 次播放 · ${rankings.artists[0].activeDays} 個活躍日</div>
                </div>
              </button>`
            : ""
        }
        ${
          topAlbum
            ? `<button type="button" class="spotlight-card" data-open-kind="album" data-open-id="${topAlbum.id}">
                ${renderArtwork(topAlbum.image, topAlbum.name, topAlbum.key, "artwork-lg")}
                <div>
                  <div class="spotlight-kicker">#1 本期專輯</div>
                  <div class="spotlight-name">${esc(topAlbum.name)}</div>
                  <div class="spotlight-meta">${esc(ctx.artists[topAlbum.artist_id].name)} · ${formatNumber(rankings.albums[0].plays)} 次</div>
                </div>
              </button>`
            : `<div class="panel"><div class="spotlight-kicker">#1 本期專輯</div><p class="muted">此期間尚無可排名的專輯資料</p></div>`
        }
        ${
          topTrack
            ? `<button type="button" class="spotlight-card" data-open-kind="track" data-open-id="${topTrack.id}">
                ${renderArtwork(topTrack.image, topTrack.name, topTrack.key, "artwork-lg")}
                <div>
                  <div class="spotlight-kicker">#1 本期單曲</div>
                  <div class="spotlight-name">${esc(topTrack.name)}</div>
                  <div class="spotlight-meta">${esc(ctx.artists[topTrack.artist_id].name)} · ${formatNumber(rankings.tracks[0].plays)} 次</div>
                </div>
              </button>`
            : ""
        }
      </div>

      <div class="grid-3">
        <div class="panel">
          <div class="panel-head">
            <h3 class="panel-title">歌曲 Top 8</h3>
            <a class="panel-sub link-btn" href="#/charts/${esc(period.id)}">全部榜單 →</a>
          </div>
          ${renderRankListHtml(ctx, rankings.tracks, "track", 8)}
        </div>
        <div class="panel">
          <div class="panel-head">
            <h3 class="panel-title">專輯 Top 8</h3>
            <span class="panel-sub">可排名 ${formatNumber(rankings.rankedAlbumTotal)}/${formatNumber(rankings.totalScrobbles)}</span>
          </div>
          ${renderRankListHtml(ctx, rankings.albums, "album", 8)}
        </div>
        <div class="panel">
          <div class="panel-head">
            <h3 class="panel-title">歌手 Top 8</h3>
            <span class="panel-sub">共 ${formatNumber(rankings.artists.length)} 位</span>
          </div>
          ${renderRankListHtml(ctx, rankings.artists, "artist", 8)}
        </div>
      </div>
    </section>

    <!-- Chapter 3: Eras & Artist Shift -->
    <section class="chapter-section">
      <div class="chapter-head">
        <div class="chapter-title-wrap">
          <span class="chapter-index">03 / ERAS</span>
          <h2 class="chapter-title">聆聽時代的輪替與換季</h2>
        </div>
        <p class="chapter-lead">${
          report.artistTimeline.longestDynasty
            ? `最長連霸冠軍：${esc(ctx.artists[report.artistTimeline.longestDynasty.artistId].name)}（連續 ${report.artistTimeline.longestDynasty.run} 期）`
            : "追蹤各階段冠軍更迭與前後期前五名移動"
        }</p>
      </div>
      <div class="grid-2">
        <div class="panel">
          <div class="panel-head">
            <h3 class="panel-title">歌手時間線</h3>
            <span class="panel-sub">冠軍色帶 + ${esc(report.artistTimeline.binLabel)}排名</span>
          </div>
          <div class="svg-host" id="chart-artist-timeline"></div>
        </div>
        <div class="panel">
          <div class="panel-head">
            <h3 class="panel-title">我的音樂換季了嗎？</h3>
            <span class="panel-sub">前後等長期間 Top 5 消長</span>
          </div>
          <div class="svg-host" id="chart-artist-shift"></div>
        </div>
      </div>
    </section>

    <!-- Chapter 4: Discoveries, Obsessions & Lifelines -->
    <section class="chapter-section">
      <div class="chapter-head">
        <div class="chapter-title-wrap">
          <span class="chapter-index">04 / OBSESSIONS & DISCOVERIES</span>
          <h2 class="chapter-title">初見的新聲音與忽然上癮的歌</h2>
        </div>
        <p class="chapter-lead">新發現代表在保存紀錄中的首次出現；播放增量則比較緊接之前的等長區間。</p>
      </div>
      <div class="grid-2" style="margin-bottom:1.15rem">
        <div class="panel">
          <div class="panel-head">
            <h3 class="panel-title">資料庫新發現</h3>
            <span class="panel-sub">${formatNumber(report.discoveries.artists.length)} 位新歌手 · ${formatNumber(report.discoveries.tracks.length)} 首新歌</span>
          </div>
          ${
            report.discoveries.artists.length || report.discoveries.tracks.length
              ? `<div class="rank-list">
                  ${report.discoveries.artists
                    .slice(0, 5)
                    .map((d) => {
                      const ar = ctx.artists[d.artistId];
                      return `
                        <button type="button" class="rank-row" data-open-kind="artist" data-open-id="${ar.id}">
                          <span class="badge badge-sage">歌手</span>
                          ${renderArtwork(ar.image, ar.name, ar.key, "artwork-sm")}
                          <span class="rank-main">
                            <div class="rank-title">${esc(ar.name)}</div>
                            <div class="rank-sub">初見於 ${esc(d.firstDate)}</div>
                          </span>
                          <span class="rank-count">${formatNumber(d.plays)} 次</span>
                        </button>
                      `;
                    })
                    .join("")}
                  ${report.discoveries.tracks
                    .slice(0, 4)
                    .map((d) => {
                      const tr = ctx.tracks[d.trackId];
                      const ar = ctx.artists[tr.artist_id];
                      return `
                        <button type="button" class="rank-row" data-open-kind="track" data-open-id="${tr.id}">
                          <span class="badge badge-gold">歌曲</span>
                          ${renderArtwork(tr.image, tr.name, tr.key, "artwork-sm")}
                          <span class="rank-main">
                            <div class="rank-title">${esc(tr.name)}</div>
                            <div class="rank-sub">${esc(ar.name)} · 初見 ${esc(d.firstDate)}</div>
                          </span>
                          <span class="rank-count">${formatNumber(d.plays)} 次</span>
                        </button>
                      `;
                    })
                    .join("")}
                </div>`
              : `<div class="empty-state">這個時期沒有新增任何初見歌手或新歌。</div>`
          }
        </div>

        <div class="panel">
          <div class="panel-head">
            <h3 class="panel-title">近期升溫／上癮單曲</h3>
            <span class="panel-sub">本期較上期播放次數增量</span>
          </div>
          ${
            !report.obsessions.canCompare
              ? `<div class="empty-state">上期資料不足，暫不比較歌曲播放增量。</div>`
              : report.obsessions.items.length
                ? `<div class="rank-list">
                    ${report.obsessions.items
                      .slice(0, 8)
                      .map((item) => {
                        const tr = ctx.tracks[item.trackId];
                        const ar = ctx.artists[tr.artist_id];
                        return `
                          <button type="button" class="rank-row" data-open-kind="track" data-open-id="${tr.id}">
                            <span class="badge badge-accent">+${item.delta}</span>
                            ${renderArtwork(tr.image, tr.name, tr.key, "artwork-sm")}
                            <span class="rank-main">
                              <div class="rank-title">${esc(tr.name)}</div>
                              <div class="rank-sub">${esc(ar.name)} · ${item.previous} → ${item.current} 次</div>
                            </span>
                            <span class="rank-count">${item.current} 次</span>
                          </button>
                        `;
                      })
                      .join("")}
                  </div>`
                : `<div class="empty-state">沒有比上期播放次數增加的歌曲。</div>`
          }
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <h3 class="panel-title">Top 5 歌曲生命線</h3>
          <span class="panel-sub">每 7 天播放分布軌跡</span>
        </div>
        <div class="svg-host" id="chart-lifelines"></div>
      </div>
    </section>

    <!-- Chapter 5: Rediscovery & Relationships -->
    <section class="chapter-section">
      <div class="chapter-head">
        <div class="chapter-title-wrap">
          <span class="chapter-index">05 / REDISCOVERY</span>
          <h2 class="chapter-title">久別重逢、被遺忘的愛歌與陪伴關係</h2>
        </div>
        <p class="chapter-lead">有些歌在某週反覆燃燒，有些歌跨越幾十天後重新出現在耳機裡。</p>
      </div>
      <div class="grid-2" style="margin-bottom:1.15rem">
        <div class="panel">
          <div class="panel-head">
            <h3 class="panel-title">回來了（相隔至少 14 天重逢）</h3>
            <span class="panel-sub">依保存紀錄中前次播放間隔排序</span>
          </div>
          ${
            report.rediscovery.reunions.length
              ? `<div class="rank-list">
                  ${report.rediscovery.reunions
                    .map((item) => {
                      const tr = ctx.tracks[item.trackId];
                      const ar = ctx.artists[tr.artist_id];
                      return `
                        <button type="button" class="rank-row" data-open-kind="track" data-open-id="${tr.id}">
                          <span class="badge badge-gold">${item.gapDays}天</span>
                          ${renderArtwork(tr.image, tr.name, tr.key, "artwork-sm")}
                          <span class="rank-main">
                            <div class="rank-title">${esc(tr.name)}</div>
                            <div class="rank-sub">${esc(ar.name)} · ${esc(item.previousDate)} → ${esc(item.returnedDate)}</div>
                          </span>
                          <span class="rank-count">${item.plays} 次</span>
                        </button>
                      `;
                    })
                    .join("")}
                </div>`
              : `<div class="empty-state">目前沒有可確認、相隔至少 14 天的回歸歌曲。</div>`
          }
        </div>

        <div class="panel">
          <div class="panel-head">
            <h3 class="panel-title">好久沒聽（前段愛歌暫別名單）</h3>
            <span class="panel-sub">前段 Top 20 中，最近 ${report.rediscovery.recentDays} 天未再播放</span>
          </div>
          ${
            report.rediscovery.forgotten.length
              ? `<div class="rank-list">
                  ${report.rediscovery.forgotten
                    .map((item) => {
                      const tr = ctx.tracks[item.trackId];
                      const ar = ctx.artists[tr.artist_id];
                      return `
                        <button type="button" class="rank-row" data-open-kind="track" data-open-id="${tr.id}">
                          <span class="badge">${esc(item.lastDate.slice(5))}</span>
                          ${renderArtwork(tr.image, tr.name, tr.key, "artwork-sm")}
                          <span class="rank-main">
                            <div class="rank-title">${esc(tr.name)}</div>
                            <div class="rank-sub">${esc(ar.name)} · 前段播放 ${item.earlierPlays} 次</div>
                          </span>
                          <span class="rank-count">最後 ${esc(item.lastDate)}</span>
                        </button>
                      `;
                    })
                    .join("")}
                </div>`
              : `<div class="empty-state">前期高頻愛歌在本期尾聲依然活躍。</div>`
          }
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <h3 class="panel-title">一首歌與你的關係（前 24 首歌曲分布）</h3>
          <span class="panel-sub">活躍天數 × 總播放次數</span>
        </div>
        <div class="svg-host" id="chart-relationships"></div>
      </div>
    </section>

    <!-- Chapter 6: Weekly Clock -->
    <section class="chapter-section">
      <div class="chapter-head">
        <div class="chapter-title-wrap">
          <span class="chapter-index">06 / LISTENING CLOCK</span>
          <h2 class="chapter-title">一週音樂作息鐘</h2>
        </div>
        <p class="chapter-lead">
          ${
            report.clock.maxCell > 0
              ? `最常在 ${weekdayLabel(report.clock.peakWeekday)}與 ${String(report.clock.peakHour).padStart(2, "0")}:00 前後按下播放（${esc(ctx.meta.timezone || "Asia/Taipei")} 時區）`
              : "尚無時段作息紀錄"
          }
        </p>
      </div>
      <div class="panel">
        <div class="svg-host" id="chart-clock"></div>
      </div>
    </section>

    <!-- Chapter 7: Memorable Days -->
    <section class="chapter-section">
      <div class="chapter-head">
        <div class="chapter-title-wrap">
          <span class="chapter-index">07 / MEMORABLE DAYS</span>
          <h2 class="chapter-title">五張值得記住的日子明信片</h2>
        </div>
        <p class="chapter-lead">點擊任一張明信片，直接翻閱當天從早到晚的完整播放時間線。</p>
      </div>
      ${
        report.memorableDays.length
          ? `<div class="postcard-grid">
              ${report.memorableDays
                .map(
                  (card) => `
                  <button type="button" class="postcard" data-open-kind="day" data-open-id="${esc(card.date)}">
                    <div class="postcard-top">
                      <span class="postcard-kind">${esc(card.kind)}</span>
                      <span class="postcard-date">${esc(card.date)}</span>
                    </div>
                    <div class="postcard-metric">${esc(card.metric)}</div>
                    <div class="postcard-detail">${esc(card.detail)}</div>
                    <div class="faint" style="margin-top:auto;font-size:0.74rem;font-family:var(--font-mono)">查看當日日記 →</div>
                  </button>
                `,
                )
                .join("")}
            </div>`
          : `<div class="empty-state">這個期間沒有可標註的日子。</div>`
      }
    </section>
  `;

  // Render interactive SVG charts
  renderCalendarHeatmap(container.querySelector("#chart-heatmap"), ctx, report.dailySeries, {
    onSelectDay: actions.openDay,
  });
  renderDailyChart(container.querySelector("#chart-daily"), ctx, report.dailySeries, {
    onSelectDay: actions.openDay,
  });
  renderArtistTimeline(container.querySelector("#chart-artist-timeline"), ctx, report.artistTimeline, {
    onSelectArtist: actions.openArtist,
  });
  renderArtistShift(container.querySelector("#chart-artist-shift"), ctx, report.artistShift, {
    onSelectArtist: actions.openArtist,
  });
  renderTrackLifelines(container.querySelector("#chart-lifelines"), ctx, report.trackLifelines, {
    onSelectTrack: actions.openTrack,
  });
  renderTrackRelationship(container.querySelector("#chart-relationships"), ctx, report.trackRelationships, {
    onSelectTrack: actions.openTrack,
  });
  renderListeningClock(container.querySelector("#chart-clock"), ctx, report.clock);

  container.querySelector('[data-action="launch-story"]')?.addEventListener("click", () => {
    actions.openStory(period.id);
  });
}
