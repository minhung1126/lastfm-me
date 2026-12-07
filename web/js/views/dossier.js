import {
  esc,
  formatHours,
  formatNumber,
  formatTime,
  formatTrackDuration,
  renderArtwork,
  safeUrl,
} from "../ui.js";
import {
  getAlbumDossier,
  getArtistDossier,
  getDayDossier,
  getTrackDossier,
} from "../analytics.js";
import { renderBarTimeline } from "../charts.js";

export function createDossierController({ drawerEl, backdropEl, getCtx }) {
  const stack = [];

  function close() {
    stack.length = 0;
    drawerEl.hidden = true;
    backdropEl.hidden = true;
    drawerEl.innerHTML = "";
    document.body.style.overflow = "";
  }

  function back() {
    if (stack.length <= 1) {
      close();
      return;
    }
    stack.pop();
    renderCurrent();
  }

  function open(kind, id, { replace = false } = {}) {
    const entry = { kind, id: kind === "day" ? String(id) : Number(id) };
    if (replace && stack.length > 0) {
      stack[stack.length - 1] = entry;
    } else {
      stack.push(entry);
    }
    renderCurrent();
    drawerEl.hidden = false;
    backdropEl.hidden = false;
    document.body.style.overflow = "hidden";
    drawerEl.querySelector(".dossier-body")?.scrollTo(0, 0);
  }

  function isOpen() {
    return !drawerEl.hidden;
  }

  function renderCurrent() {
    const ctx = getCtx();
    const top = stack[stack.length - 1];
    if (!ctx || !top) {
      close();
      return;
    }

    let bodyHtml = "";
    let headerLabel = "";
    let monthlySeries = null;

    if (top.kind === "artist") {
      const d = getArtistDossier(ctx, top.id);
      if (!d) {
        bodyHtml = `<div class="empty-state">找不到此歌手資料。</div>`;
      } else {
        headerLabel = "歌手深度檔案";
        monthlySeries = d.monthlySeries;
        const { artist } = d;
        bodyHtml = `
          <div class="dossier-hero">
            ${renderArtwork(artist.image, artist.name, artist.key, "artwork-lg")}
            <div style="min-width:0">
              <div class="spotlight-kicker">ARTIST DOSSIER</div>
              <h2 class="serif" id="dossier-title" style="margin:0.15rem 0;font-size:1.55rem">${esc(artist.name)}</h2>
              <div class="muted" style="font-size:0.84rem">資料庫初見：${esc(artist.first_date)} · 最近播放：${esc(artist.last_date)}</div>
            </div>
          </div>

          <div class="dossier-kpis">
            <div class="dossier-kpi"><div class="dossier-kpi-val">${formatNumber(artist.plays)}</div><div class="dossier-kpi-label">總播放（${d.sharePct.toFixed(1)}%）</div></div>
            <div class="dossier-kpi"><div class="dossier-kpi-val">${d.hours > 0 ? `${formatHours(d.hours)}h` : "—"}</div><div class="dossier-kpi-label">估計時數</div></div>
            <div class="dossier-kpi"><div class="dossier-kpi-val">${artist.active_days}</div><div class="dossier-kpi-label">活躍日數</div></div>
            <div class="dossier-kpi"><div class="dossier-kpi-val">${d.longestStreak} 天</div><div class="dossier-kpi-label">最長連聽</div></div>
          </div>

          <div class="dossier-section">
            <h3>各月陪伴走勢</h3>
            <div class="panel" style="padding:0.75rem"><div class="svg-host" id="dossier-timeline-chart"></div></div>
          </div>

          <div class="dossier-section">
            <h3>該歌手熱門曲目 (${d.topTracks.length})</h3>
            <div class="rank-list">
              ${d.topTracks
                .slice(0, 12)
                .map((item, idx) => {
                  const tr = ctx.tracks[item.id];
                  const al = tr.album_id >= 0 ? ctx.albums[tr.album_id] : null;
                  return `
                    <button type="button" class="rank-row" data-dossier-kind="track" data-dossier-id="${tr.id}">
                      <span class="rank-num">${String(idx + 1).padStart(2, "0")}</span>
                      ${renderArtwork(tr.image, tr.name, tr.key, "artwork-sm")}
                      <span class="rank-main">
                        <div class="rank-title">${esc(tr.name)}</div>
                        <div class="rank-sub">${al ? esc(al.name) : "未記錄專輯"} · ${formatTrackDuration(tr.duration_ms)}</div>
                      </span>
                      <span class="rank-count">${formatNumber(item.plays)} 次</span>
                    </button>
                  `;
                })
                .join("")}
            </div>
          </div>

          ${
            d.topAlbums.length
              ? `<div class="dossier-section">
                  <h3>相關專輯 (${d.topAlbums.length})</h3>
                  <div class="rank-list">
                    ${d.topAlbums
                      .slice(0, 8)
                      .map((item, idx) => {
                        const al = ctx.albums[item.id];
                        return `
                          <button type="button" class="rank-row" data-dossier-kind="album" data-dossier-id="${al.id}">
                            <span class="rank-num">${String(idx + 1).padStart(2, "0")}</span>
                            ${renderArtwork(al.image, al.name, al.key, "artwork-sm")}
                            <span class="rank-main">
                              <div class="rank-title">${esc(al.name)}</div>
                              <div class="rank-sub">${al.track_count} 首曲目 · ${al.active_days} 天</div>
                            </span>
                            <span class="rank-count">${formatNumber(item.plays)} 次</span>
                          </button>
                        `;
                      })
                      .join("")}
                  </div>
                </div>`
              : ""
          }

          <div class="dossier-section">
            <h3>近期播放足跡</h3>
            ${d.recentEvents
              .slice(0, 18)
              .map((ev) => {
                const tr = ctx.tracks[ev.trackId];
                return `
                  <div class="diary-row">
                    <button type="button" class="link-btn tabular diary-time" data-dossier-kind="day" data-dossier-id="${esc(ev.date)}">${esc(ev.date.slice(5))}</button>
                    <span class="diary-time">${formatTime(ev.hour, ev.minute)}</span>
                    <button type="button" class="link-btn" data-dossier-kind="track" data-dossier-id="${tr.id}">${esc(tr.name)}</button>
                  </div>
                `;
              })
              .join("")}
          </div>
        `;
      }
    } else if (top.kind === "album") {
      const d = getAlbumDossier(ctx, top.id);
      if (!d) {
        bodyHtml = `<div class="empty-state">找不到此專輯資料。</div>`;
      } else {
        headerLabel = "專輯深度檔案";
        monthlySeries = d.monthlySeries;
        const { album, artist } = d;
        bodyHtml = `
          <div class="dossier-hero">
            ${renderArtwork(album.image, album.name, album.key, "artwork-lg")}
            <div style="min-width:0">
              <div class="spotlight-kicker">ALBUM DOSSIER</div>
              <h2 class="serif" id="dossier-title" style="margin:0.15rem 0;font-size:1.5rem">${esc(album.name)}</h2>
              <div style="margin-bottom:0.25rem">
                <button type="button" class="link-btn" data-dossier-kind="artist" data-dossier-id="${artist.id}">${esc(artist.name)}</button>
              </div>
              <div class="muted" style="font-size:0.82rem">初見：${esc(album.first_date)} · 最近：${esc(album.last_date)}</div>
            </div>
          </div>

          <div class="dossier-kpis">
            <div class="dossier-kpi"><div class="dossier-kpi-val">${formatNumber(album.plays)}</div><div class="dossier-kpi-label">總播放</div></div>
            <div class="dossier-kpi"><div class="dossier-kpi-val">${d.hours > 0 ? `${formatHours(d.hours)}h` : "—"}</div><div class="dossier-kpi-label">估計時數</div></div>
            <div class="dossier-kpi"><div class="dossier-kpi-val">${album.track_count}</div><div class="dossier-kpi-label">收錄曲目</div></div>
            <div class="dossier-kpi"><div class="dossier-kpi-val">${album.active_days} 天</div><div class="dossier-kpi-label">活躍日數</div></div>
          </div>

          <div class="dossier-section">
            <h3>各月播放走勢</h3>
            <div class="panel" style="padding:0.75rem"><div class="svg-host" id="dossier-timeline-chart"></div></div>
          </div>

          <div class="dossier-section">
            <h3>專輯曲目清單</h3>
            <div class="rank-list">
              ${d.tracks
                .map((item, idx) => {
                  const tr = ctx.tracks[item.id];
                  return `
                    <button type="button" class="rank-row" data-dossier-kind="track" data-dossier-id="${tr.id}">
                      <span class="rank-num">${String(idx + 1).padStart(2, "0")}</span>
                      ${renderArtwork(tr.image, tr.name, tr.key, "artwork-sm")}
                      <span class="rank-main">
                        <div class="rank-title">${esc(tr.name)}</div>
                        <div class="rank-sub">${formatTrackDuration(tr.duration_ms)} · 最近 ${esc(tr.last_date)}</div>
                      </span>
                      <span class="rank-count">${formatNumber(item.plays)} 次</span>
                    </button>
                  `;
                })
                .join("")}
            </div>
          </div>
        `;
      }
    } else if (top.kind === "track") {
      const d = getTrackDossier(ctx, top.id);
      if (!d) {
        bodyHtml = `<div class="empty-state">找不到此歌曲資料。</div>`;
      } else {
        headerLabel = "單曲生命檔案";
        monthlySeries = d.monthlySeries;
        const { track, artist, album } = d;
        const extUrl = safeUrl(track.url);
        bodyHtml = `
          <div class="dossier-hero">
            ${renderArtwork(track.image, track.name, track.key, "artwork-lg")}
            <div style="min-width:0">
              <div class="spotlight-kicker">TRACK DOSSIER ${track.loved ? "· ♥ LOVED" : ""}</div>
              <h2 class="serif" id="dossier-title" style="margin:0.15rem 0;font-size:1.5rem">${esc(track.name)}</h2>
              <div style="display:flex;flex-wrap:wrap;gap:0.35rem 0.7rem;font-size:0.88rem;margin-bottom:0.25rem">
                <button type="button" class="link-btn" data-dossier-kind="artist" data-dossier-id="${artist.id}">${esc(artist.name)}</button>
                ${album ? `<span class="faint">/</span><button type="button" class="link-btn muted" data-dossier-kind="album" data-dossier-id="${album.id}">${esc(album.name)}</button>` : ""}
              </div>
              <div class="muted" style="font-size:0.8rem">
                ${formatTrackDuration(track.duration_ms)} · 初見 ${esc(track.first_date)}
                ${extUrl ? ` · <a class="link-btn" href="${esc(extUrl)}" target="_blank" rel="noopener noreferrer">Last.fm ↗</a>` : ""}
              </div>
            </div>
          </div>

          <div class="dossier-kpis">
            <div class="dossier-kpi"><div class="dossier-kpi-val">${formatNumber(track.plays)}</div><div class="dossier-kpi-label">總播放</div></div>
            <div class="dossier-kpi"><div class="dossier-kpi-val">${track.active_days} 天</div><div class="dossier-kpi-label">活躍日數</div></div>
            <div class="dossier-kpi"><div class="dossier-kpi-val">${d.peakCount} 次</div><div class="dossier-kpi-label">單日峰值 (${d.peakDay ? d.peakDay.slice(5) : "—"})</div></div>
            <div class="dossier-kpi"><div class="dossier-kpi-val">${d.maxGap > 0 ? `${d.maxGap} 天` : "—"}</div><div class="dossier-kpi-label">最長相隔</div></div>
          </div>

          <div class="dossier-section">
            <h3>各月生命線</h3>
            <div class="panel" style="padding:0.75rem"><div class="svg-host" id="dossier-timeline-chart"></div></div>
          </div>

          <div class="dossier-section">
            <h3>歷史播放紀錄（點擊日期查看當日全清單）</h3>
            ${d.playEvents
              .map(
                (ev) => `
                <div class="diary-row">
                  <span class="diary-time">${formatTime(ev.hour, ev.minute)}</span>
                  <button type="button" class="link-btn tabular" data-dossier-kind="day" data-dossier-id="${esc(ev.date)}">${esc(ev.date)}</button>
                  <span class="muted" style="font-size:0.82rem;text-align:right">打開當日日記 →</span>
                </div>
              `,
              )
              .join("")}
          </div>
        `;
      }
    } else if (top.kind === "day") {
      const d = getDayDossier(ctx, top.id);
      if (!d) {
        bodyHtml = `<div class="empty-state">找不到該日播放紀錄。</div>`;
      } else {
        headerLabel = "單日播放日記";
        bodyHtml = `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;margin-bottom:1rem">
            <button type="button" class="btn btn-sm" ${d.prevActiveDate ? `data-dossier-replace="1" data-dossier-kind="day" data-dossier-id="${esc(d.prevActiveDate)}"` : "disabled"}>← 前一個活躍日</button>
            <button type="button" class="btn btn-sm" ${d.nextActiveDate ? `data-dossier-replace="1" data-dossier-kind="day" data-dossier-id="${esc(d.nextActiveDate)}"` : "disabled"}>後一個活躍日 →</button>
          </div>

          <div style="margin-bottom:1.1rem">
            <div class="spotlight-kicker">${esc(d.weekdayLabel)} · LISTENING DIARY</div>
            <h2 class="serif tabular" id="dossier-title" style="margin:0.15rem 0;font-size:1.75rem">${esc(d.date)}</h2>
            <p class="muted" style="margin:0;font-size:0.86rem">
              共 ${formatNumber(d.scrobbles)} 次播放 · ${d.uniqueArtists} 位歌手${
          d.hours > 0 ? ` · 估計 ${formatHours(d.hours)} 小時（涵蓋率 ${d.durationCoveragePct.toFixed(0)}%）` : ""
        }
            </p>
          </div>

          ${
            d.discoveredArtists.length || d.discoveredTracks.length
              ? `<div style="display:flex;flex-wrap:wrap;gap:0.4rem;margin-bottom:1rem">
                  ${d.discoveredArtists.length ? `<span class="badge badge-sage">當日新認識 ${d.discoveredArtists.length} 位歌手</span>` : ""}
                  ${d.discoveredTracks.length ? `<span class="badge badge-gold">當日初見 ${d.discoveredTracks.length} 首歌曲</span>` : ""}
                </div>`
              : ""
          }

          <div class="dossier-section">
            <h3>完整播放時間線（${esc(ctx.meta.timezone || "Asia/Taipei")}）</h3>
            ${
              d.timeline.length
                ? d.timeline
                    .map((item) => {
                      const tr = item.track;
                      const ar = item.artist;
                      const al = item.album;
                      return `
                        <div class="diary-row">
                          <span class="diary-time">${formatTime(item.hour, item.minute)}</span>
                          ${renderArtwork(tr?.image || "", tr?.name || "未知曲目", tr?.key || "unknown", "artwork-sm")}
                          <div style="min-width:0">
                            <div>
                              ${
                                tr
                                  ? `<button type="button" class="link-btn" data-dossier-kind="track" data-dossier-id="${tr.id}">${esc(tr.name)}</button>`
                                  : `<span class="muted">未記錄曲名</span>`
                              }
                            </div>
                            <div class="rank-sub">
                              ${
                                ar
                                  ? `<button type="button" class="link-btn muted" style="font-weight:400" data-dossier-kind="artist" data-dossier-id="${ar.id}">${esc(ar.name)}</button>`
                                  : "未知歌手"
                              }
                              ${al ? ` · <button type="button" class="link-btn faint" style="font-weight:400" data-dossier-kind="album" data-dossier-id="${al.id}">${esc(al.name)}</button>` : ""}
                            </div>
                          </div>
                        </div>
                      `;
                    })
                    .join("")
                : `<div class="empty-state">這一天沒有播放紀錄。</div>`
            }
          </div>
        `;
      }
    }

    drawerEl.innerHTML = `
      <div class="dossier-header">
        <div class="dossier-nav-group">
          ${stack.length > 1 ? `<button type="button" class="btn btn-sm" id="dossier-back-btn">← 返回</button>` : ""}
          <span class="faint tabular" style="font-size:0.8rem">${esc(headerLabel)}</span>
        </div>
        <button type="button" class="btn btn-ghost btn-sm" id="dossier-close-btn">關閉 ESC</button>
      </div>
      <div class="dossier-body">${bodyHtml}</div>
    `;

    if (monthlySeries) {
      const chartHost = drawerEl.querySelector("#dossier-timeline-chart");
      if (chartHost) renderBarTimeline(chartHost, monthlySeries);
    }

    drawerEl.querySelector("#dossier-close-btn")?.addEventListener("click", close);
    drawerEl.querySelector("#dossier-back-btn")?.addEventListener("click", back);
    drawerEl.querySelectorAll("[data-dossier-kind]").forEach((el) => {
      el.addEventListener("click", () => {
        open(el.dataset.dossierKind, el.dataset.dossierId, {
          replace: el.dataset.dossierReplace === "1",
        });
      });
    });
  }

  backdropEl.addEventListener("click", close);

  return { open, close, back, isOpen };
}
