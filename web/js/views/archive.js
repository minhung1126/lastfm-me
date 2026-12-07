import { esc, formatNumber, formatTrackDuration, renderArtwork } from "../ui.js";
import { offsetToDate } from "../analytics.js";

let activeArchiveTab = "artists";
let archiveQuery = "";
let archiveSort = "plays";

export function renderArchiveView(container, ctx) {
  if (!ctx.hasData) {
    container.innerHTML = `<div class="empty-state">檔案館目前是空的，請先執行資料抓取。</div>`;
    return;
  }

  const dayEntries = Array.from(ctx.eventsByDay.entries())
    .map(([dOff, indices]) => {
      const date = offsetToDate(ctx, dOff);
      const counts = new Map();
      for (const idx of indices) {
        const tid = ctx.events[idx][5];
        if (tid >= 0) counts.set(tid, (counts.get(tid) || 0) + 1);
      }
      const topTid = counts.size ? Array.from(counts.entries()).sort((a, b) => b[1] - a[1])[0][0] : null;
      return {
        date,
        plays: indices.length,
        topTrack: topTid !== null ? ctx.tracks[topTid] : null,
      };
    })
    .sort((a, b) => b.date.localeCompare(a.date));

  const tabs = [
    { key: "artists", label: `歌手 (${ctx.artists.length})` },
    { key: "albums", label: `專輯 (${ctx.albums.length})` },
    { key: "tracks", label: `歌曲 (${ctx.tracks.length})` },
    { key: "days", label: `聽歌日記 (${dayEntries.length} 天)` },
  ];

  const renderGrid = () => {
    const host = container.querySelector("#archive-grid-host");
    if (!host) return;
    const q = archiveQuery.trim().toLowerCase();

    if (activeArchiveTab === "days") {
      let rows = dayEntries.filter((d) => !q || d.date.includes(q) || (d.topTrack && d.topTrack.name.toLowerCase().includes(q)));
      if (archiveSort === "plays") {
        rows = [...rows].sort((a, b) => b.plays - a.plays || b.date.localeCompare(a.date));
      } else {
        rows = [...rows].sort((a, b) => b.date.localeCompare(a.date));
      }

      if (!rows.length) {
        host.innerHTML = `<div class="empty-state">沒有符合篩選條件的日期。</div>`;
        return;
      }

      host.innerHTML = `
        <div class="archive-grid">
          ${rows
            .slice(0, 120)
            .map((d) => `
              <button type="button" class="archive-card" data-open-kind="day" data-open-id="${esc(d.date)}">
                ${renderArtwork(d.topTrack?.image || "", d.date, d.date, "artwork-md")}
                <div class="archive-info">
                  <div class="archive-title tabular">${esc(d.date)}</div>
                  <div class="archive-meta">${formatNumber(d.plays)} 次播放</div>
                  <div class="archive-meta">${d.topTrack ? `主打：${esc(d.topTrack.name)}` : ""}</div>
                </div>
              </button>
            `)
            .join("")}
        </div>
      `;
      return;
    }

    let items = [];
    if (activeArchiveTab === "artists") {
      items = ctx.artists.filter((a) => !q || a.name.toLowerCase().includes(q));
    } else if (activeArchiveTab === "albums") {
      items = ctx.albums.filter((al) => {
        const ar = ctx.artists[al.artist_id];
        return !q || al.name.toLowerCase().includes(q) || ar.name.toLowerCase().includes(q);
      });
    } else {
      items = ctx.tracks.filter((tr) => {
        const ar = ctx.artists[tr.artist_id];
        return !q || tr.name.toLowerCase().includes(q) || ar.name.toLowerCase().includes(q);
      });
    }

    items = [...items].sort((a, b) => {
      if (archiveSort === "first") return a.first_date.localeCompare(b.first_date) || b.plays - a.plays;
      if (archiveSort === "recent") return b.last_date.localeCompare(a.last_date) || b.plays - a.plays;
      if (archiveSort === "days") return b.active_days - a.active_days || b.plays - a.plays;
      if (archiveSort === "name") return a.name.localeCompare(b.name);
      return b.plays - a.plays;
    });

    if (!items.length) {
      host.innerHTML = `<div class="empty-state">找不到符合「${esc(archiveQuery)}」的紀錄。</div>`;
      return;
    }

    const kind = activeArchiveTab === "artists" ? "artist" : activeArchiveTab === "albums" ? "album" : "track";
    const shown = items.slice(0, 120);

    host.innerHTML = `
      <div class="archive-grid">
        ${shown
          .map((item) => {
            let sub = "";
            if (kind === "artist") {
              sub = `${item.track_count} 首曲目 · 初見 ${item.first_date}`;
            } else if (kind === "album") {
              const ar = ctx.artists[item.artist_id];
              sub = `${ar.name} · ${item.track_count} 曲`;
            } else {
              const ar = ctx.artists[item.artist_id];
              sub = `${ar.name} · ${formatTrackDuration(item.duration_ms)}`;
            }

            return `
              <button type="button" class="archive-card" data-open-kind="${kind}" data-open-id="${item.id}">
                ${renderArtwork(item.image, item.name, item.key, "artwork-md")}
                <div class="archive-info">
                  <div class="archive-title">${esc(item.name)}</div>
                  <div class="archive-meta">${esc(sub)}</div>
                  <div class="archive-meta tabular">${formatNumber(item.plays)} 次 · ${item.active_days} 天 · 最近 ${esc(item.last_date)}</div>
                </div>
              </button>
            `;
          })
          .join("")}
      </div>
      ${items.length > shown.length ? `<p class="panel-note">顯示前 ${shown.length} 筆（共 ${items.length} 筆），可用搜尋縮小範圍。</p>` : ""}
    `;
  };

  container.innerHTML = `
    <section class="chapter-section">
      <div class="chapter-head">
        <div class="chapter-title-wrap">
          <span class="chapter-index">ARCHIVE / INDEX</span>
          <h1 class="chapter-title">音樂典藏檔案館</h1>
        </div>
        <p class="chapter-lead">瀏覽保存歷史中的每一位歌手、每一張專輯、每一首單曲與每一天的播放日記。</p>
      </div>

      <div class="toolbar-row">
        <div class="tab-bar" style="margin:0" role="tablist">
          ${tabs
            .map(
              (t) => `
              <button type="button" role="tab" aria-selected="${t.key === activeArchiveTab}" class="chip ${t.key === activeArchiveTab ? "is-active" : ""}" data-archive-tab="${t.key}">
                ${esc(t.label)}
              </button>
            `,
            )
            .join("")}
        </div>

        <div style="display:flex;gap:0.55rem;flex-wrap:wrap;align-items:center">
          <input type="search" class="filter-input" id="archive-search-input" placeholder="過濾名稱或日期…" value="${esc(archiveQuery)}">
          <select class="period-select" id="archive-sort-select" aria-label="排序方式">
            <option value="plays" ${archiveSort === "plays" ? "selected" : ""}>依播放次數</option>
            <option value="recent" ${archiveSort === "recent" ? "selected" : ""}>依最近播放</option>
            <option value="first" ${archiveSort === "first" ? "selected" : ""}>依首次遇見</option>
            <option value="days" ${archiveSort === "days" ? "selected" : ""}>依活躍天數</option>
            <option value="name" ${archiveSort === "name" ? "selected" : ""}>依名稱排序</option>
          </select>
        </div>
      </div>

      <div id="archive-grid-host"></div>
    </section>
  `;

  renderGrid();

  container.querySelectorAll("[data-archive-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeArchiveTab = btn.dataset.archiveTab;
      renderArchiveView(container, ctx);
    });
  });

  container.querySelector("#archive-search-input")?.addEventListener("input", (ev) => {
    archiveQuery = ev.target.value;
    renderGrid();
  });

  container.querySelector("#archive-sort-select")?.addEventListener("change", (ev) => {
    archiveSort = ev.target.value;
    renderGrid();
  });
}
