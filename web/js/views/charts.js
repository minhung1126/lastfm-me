import { esc, formatHours, formatNumber, renderArtwork } from "../ui.js";
import { computePeriodReport } from "../analytics.js";

let activeEntityTab = "tracks";
let filterText = "";

export function renderChartsView(container, ctx, period) {
  if (!ctx.hasData) {
    container.innerHTML = `<div class="empty-state">尚未保存任何 scrobble 資料。</div>`;
    return;
  }

  const report = computePeriodReport(ctx, period);
  const { rankings } = report;

  const tabs = [
    { key: "tracks", label: `歌曲 (${rankings.tracks.length})` },
    { key: "albums", label: `專輯 (${rankings.albums.length})` },
    { key: "artists", label: `歌手 (${rankings.artists.length})` },
  ];

  const renderRows = () => {
    const host = container.querySelector("#charts-list-host");
    if (!host) return;
    const q = filterText.trim().toLowerCase();
    const list = rankings[activeEntityTab] || [];
    const filtered = list.filter((item) => {
      if (!q) return true;
      if (activeEntityTab === "tracks") {
        const tr = ctx.tracks[item.id];
        const ar = ctx.artists[tr.artist_id];
        const al = tr.album_id >= 0 ? ctx.albums[tr.album_id] : null;
        return (
          tr.name.toLowerCase().includes(q) ||
          ar.name.toLowerCase().includes(q) ||
          (al && al.name.toLowerCase().includes(q))
        );
      }
      if (activeEntityTab === "albums") {
        const al = ctx.albums[item.id];
        const ar = ctx.artists[al.artist_id];
        return al.name.toLowerCase().includes(q) || ar.name.toLowerCase().includes(q);
      }
      return ctx.artists[item.id].name.toLowerCase().includes(q);
    });

    const maxPlays = Math.max(1, list[0]?.plays || 1);
    const shown = filtered.slice(0, 100);

    if (!shown.length) {
      host.innerHTML = `<div class="empty-state">找不到符合「${esc(filterText)}」的項目。</div>`;
      return;
    }

    host.innerHTML = `
      <div class="rank-list">
        ${shown
          .map((item, idx) => {
            const origRank = list.indexOf(item) + 1;
            const rankClass = origRank <= 3 ? `is-top${origRank}` : "";
            const pct = Math.max(3, Math.round((item.plays * 100) / maxPlays));
            let title = "";
            let sub = "";
            let image = "";
            let seed = "";
            let kind = "track";

            if (activeEntityTab === "tracks") {
              kind = "track";
              const tr = ctx.tracks[item.id];
              const ar = ctx.artists[tr.artist_id];
              const al = tr.album_id >= 0 ? ctx.albums[tr.album_id] : null;
              title = tr.name;
              sub = `${ar.name}${al ? ` · ${al.name}` : ""} · ${item.activeDays} 個活躍日`;
              image = tr.image;
              seed = tr.key;
            } else if (activeEntityTab === "albums") {
              kind = "album";
              const al = ctx.albums[item.id];
              const ar = ctx.artists[al.artist_id];
              title = al.name;
              sub = `${ar.name} · ${item.activeDays} 個活躍日`;
              image = al.image;
              seed = al.key;
            } else {
              kind = "artist";
              const ar = ctx.artists[item.id];
              title = ar.name;
              sub = `${item.activeDays} 個活躍日 · ${ar.track_count} 首曲目`;
              image = ar.image;
              seed = ar.key;
            }

            const share = rankings.totalScrobbles
              ? ((item.plays * 100) / rankings.totalScrobbles).toFixed(1)
              : "0.0";

            return `
              <button type="button" class="rank-row ${rankClass}" data-open-kind="${kind}" data-open-id="${item.id}">
                <span class="rank-num">${String(origRank).padStart(2, "0")}</span>
                ${renderArtwork(image, title, seed, "artwork-sm")}
                <span class="rank-main">
                  <div class="rank-title">${esc(title)}</div>
                  <div class="rank-sub">${esc(sub)}</div>
                  <div class="rank-bar-track"><div class="rank-bar-fill" style="width:${pct}%"></div></div>
                </span>
                <span class="rank-count">
                  ${formatNumber(item.plays)} 次
                  <span class="faint" style="font-size:0.72rem;display:block">${share}%</span>
                </span>
              </button>
            `;
          })
          .join("")}
      </div>
      ${
        filtered.length > shown.length
          ? `<p class="panel-note">僅顯示前 ${shown.length} 名（共 ${filtered.length} 筆符合項目）。</p>`
          : ""
      }
    `;
  };

  container.innerHTML = `
    <section class="chapter-section">
      <div class="chapter-head">
        <div class="chapter-title-wrap">
          <span class="chapter-index">CHARTS / ${esc(period.label)}</span>
          <h1 class="chapter-title">${esc(period.label)}完整排行榜</h1>
        </div>
        <p class="chapter-lead">${esc(period.subtitle)} · 共 ${formatNumber(rankings.totalScrobbles)} 次播放${
    report.overview.durationCovered > 0 ? ` · 約 ${formatHours(report.overview.hours)} 小時` : ""
  }</p>
      </div>

      <div class="toolbar-row">
        <div class="tab-bar" style="margin:0" role="tablist">
          ${tabs
            .map(
              (t) => `
              <button type="button" role="tab" aria-selected="${t.key === activeEntityTab}" class="chip ${t.key === activeEntityTab ? "is-active" : ""}" data-chart-tab="${t.key}">
                ${esc(t.label)}
              </button>
            `,
            )
            .join("")}
        </div>
        <input type="search" class="filter-input" id="charts-filter-input" placeholder="篩選歌名、歌手或專輯…" value="${esc(filterText)}">
      </div>

      <div class="panel">
        ${
          activeEntityTab === "albums"
            ? `<p class="panel-note" style="margin:0 0 0.75rem">缺專輯名稱的紀錄不納入專輯榜：可排名播放數 ${formatNumber(rankings.rankedAlbumTotal)} / ${formatNumber(rankings.totalScrobbles)}（含 track.getInfo 補查結果）。</p>`
            : ""
        }
        <div id="charts-list-host"></div>
      </div>
    </section>
  `;

  renderRows();

  container.querySelectorAll("[data-chart-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeEntityTab = btn.dataset.chartTab;
      renderChartsView(container, ctx, period);
    });
  });

  container.querySelector("#charts-filter-input")?.addEventListener("input", (ev) => {
    filterText = ev.target.value;
    renderRows();
  });
}
