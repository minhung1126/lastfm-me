import {
  ensureImageFallbackHandler,
  esc,
  formatNumber,
  hideTooltip,
  initThemeToggle,
  initTooltip,
  renderArtwork,
} from "./ui.js";
import {
  prepareDataset,
  resolvePeriod,
  searchCatalog,
} from "./analytics.js";
import { renderRecapView } from "./views/recap.js";
import { renderChronicleView } from "./views/chronicle.js";
import { renderChartsView } from "./views/charts.js";
import { renderArchiveView } from "./views/archive.js";
import { createDossierController } from "./views/dossier.js";
import { createStoryController } from "./views/story.js";

const state = {
  ctx: null,
  route: "recap",
  periodId: "all",
};

function parseHash() {
  const raw = window.location.hash.replace(/^#/, "") || "/recap/all";
  const parts = raw.split("/").filter(Boolean);
  const head = parts[0] || "recap";

  if (head === "chronicle") {
    return { route: "chronicle", periodId: state.periodId };
  }
  if (head === "archive") {
    return { route: "archive", periodId: state.periodId };
  }
  if (head === "charts") {
    return { route: "charts", periodId: decodeURIComponent(parts.slice(1).join("/") || state.periodId || "all") };
  }
  return { route: "recap", periodId: decodeURIComponent(parts.slice(1).join("/") || "all") };
}

function renderPeriodBar(periodBarWrap, periodBar, ctx, route, activePeriodId) {
  if (!ctx || !ctx.hasData || (route !== "recap" && route !== "charts")) {
    periodBarWrap.hidden = true;
    return;
  }
  periodBarWrap.hidden = false;
  const targetPrefix = route === "charts" ? "#/charts" : "#/recap";
  const { rolling, years, quarters, months, weeks } = ctx.chapters;

  const isSelected = (id) => id === activePeriodId;
  const selectedYear = activePeriodId.startsWith("year:") ? activePeriodId : "";
  const selectedQuarter = activePeriodId.startsWith("quarter:") ? activePeriodId : "";
  const selectedMonth = activePeriodId.startsWith("month:") ? activePeriodId : "";
  const selectedWeek = activePeriodId.startsWith("week:") ? activePeriodId : "";

  const selectHtml = (label, items, prefix, currentVal) => {
    if (!items || !items.length) return "";
    return `
      <select class="period-select ${currentVal ? "is-active" : ""}" data-period-select="${prefix}" aria-label="${esc(label)}">
        <option value="">${esc(label)}…</option>
        ${items
          .map((item) => {
            const val = `${prefix}:${item.id}`;
            return `<option value="${esc(val)}" ${val === currentVal ? "selected" : ""}>${esc(item.label)} (${formatNumber(item.scrobbles)})</option>`;
          })
          .join("")}
      </select>
    `;
  };

  periodBar.innerHTML = `
    <div class="period-group">
      <a class="chip ${isSelected("all") ? "is-active" : ""}" href="${targetPrefix}/all">全部歷史</a>
      ${(rolling || [])
        .map((r) => {
          const pid = `rolling:${r.id}`;
          return `<a class="chip ${isSelected(pid) ? "is-active" : ""}" href="${targetPrefix}/${esc(pid)}">${esc(r.label)}</a>`;
        })
        .join("")}
    </div>
    <span class="period-divider" aria-hidden="true"></span>
    <div class="period-group">
      <span class="period-group-label">歷史期別</span>
      ${selectHtml("年份", years, "year", selectedYear)}
      ${selectHtml("季度", quarters, "quarter", selectedQuarter)}
      ${selectHtml("月份", months, "month", selectedMonth)}
      ${selectHtml("週報", weeks, "week", selectedWeek)}
    </div>
  `;

  periodBar.querySelectorAll("[data-period-select]").forEach((sel) => {
    sel.addEventListener("change", () => {
      if (sel.value) {
        window.location.hash = `${targetPrefix}/${sel.value}`;
      }
    });
  });
}

function updateNavChrome(route, periodId) {
  document.querySelectorAll(".main-nav .nav-link").forEach((link) => {
    const isMatch = link.dataset.route === route;
    link.classList.toggle("is-active", isMatch);
    if (link.dataset.route === "recap") {
      link.setAttribute("href", `#/recap/${encodeURIComponent(periodId || "all")}`);
    } else if (link.dataset.route === "charts") {
      link.setAttribute("href", `#/charts/${encodeURIComponent(periodId || "all")}`);
    }
  });
}

async function init() {
  ensureImageFallbackHandler();
  initTooltip();
  initThemeToggle(
    document.getElementById("theme-toggle-btn"),
    document.getElementById("theme-toggle-icon"),
  );

  const mainEl = document.getElementById("main-content");
  const periodBarWrap = document.getElementById("period-bar-wrap");
  const periodBar = document.getElementById("period-bar");
  const subtitleEl = document.getElementById("masthead-subtitle");
  const footerMetaEl = document.getElementById("footer-meta");
  const footerBuildEl = document.getElementById("footer-build-info");

  const dossier = createDossierController({
    drawerEl: document.getElementById("dossier-drawer"),
    backdropEl: document.getElementById("dossier-backdrop"),
    getCtx: () => state.ctx,
  });

  const story = createStoryController({
    overlayEl: document.getElementById("story-modal"),
    getCtx: () => state.ctx,
    onNavigate: (hash) => {
      window.location.hash = hash;
    },
  });

  const searchModal = document.getElementById("search-modal");
  const searchInput = document.getElementById("search-input");
  const searchResults = document.getElementById("search-results");

  function renderSearchResults(query) {
    if (!state.ctx) return;
    const res = searchCatalog(state.ctx, query);
    const sections = [];

    if (res.days.length) {
      sections.push(`
        <div style="padding:0.35rem 0.6rem;font-size:0.74rem;color:var(--gold);font-family:var(--font-mono)">日期日記</div>
        ${res.days
          .map(
            (d) => `
            <button type="button" class="rank-row" data-search-kind="day" data-search-id="${esc(d.date)}">
              <span class="badge">日記</span>
              <span></span>
              <span class="rank-main"><div class="rank-title tabular">${esc(d.date)}</div></span>
              <span class="rank-count">${formatNumber(d.count)} 次</span>
            </button>
          `,
          )
          .join("")}
      `);
    }

    if (res.artists.length) {
      sections.push(`
        <div style="padding:0.35rem 0.6rem;font-size:0.74rem;color:var(--ink-muted);font-family:var(--font-mono)">歌手</div>
        ${res.artists
          .map(
            (a) => `
            <button type="button" class="rank-row" data-search-kind="artist" data-search-id="${a.id}">
              <span class="badge">歌手</span>
              ${renderArtwork(a.image, a.name, a.key, "artwork-sm")}
              <span class="rank-main"><div class="rank-title">${esc(a.name)}</div><div class="rank-sub">${a.track_count} 首曲目 · ${a.active_days} 天</div></span>
              <span class="rank-count">${formatNumber(a.plays)} 次</span>
            </button>
          `,
          )
          .join("")}
      `);
    }

    if (res.albums.length) {
      sections.push(`
        <div style="padding:0.35rem 0.6rem;font-size:0.74rem;color:var(--ink-muted);font-family:var(--font-mono)">專輯</div>
        ${res.albums
          .map((al) => {
            const ar = state.ctx.artists[al.artist_id];
            return `
              <button type="button" class="rank-row" data-search-kind="album" data-search-id="${al.id}">
                <span class="badge">專輯</span>
                ${renderArtwork(al.image, al.name, al.key, "artwork-sm")}
                <span class="rank-main"><div class="rank-title">${esc(al.name)}</div><div class="rank-sub">${esc(ar.name)}</div></span>
                <span class="rank-count">${formatNumber(al.plays)} 次</span>
              </button>
            `;
          })
          .join("")}
      `);
    }

    if (res.tracks.length) {
      sections.push(`
        <div style="padding:0.35rem 0.6rem;font-size:0.74rem;color:var(--ink-muted);font-family:var(--font-mono)">歌曲</div>
        ${res.tracks
          .map((tr) => {
            const ar = state.ctx.artists[tr.artist_id];
            return `
              <button type="button" class="rank-row" data-search-kind="track" data-search-id="${tr.id}">
                <span class="badge">歌曲</span>
                ${renderArtwork(tr.image, tr.name, tr.key, "artwork-sm")}
                <span class="rank-main"><div class="rank-title">${esc(tr.name)}</div><div class="rank-sub">${esc(ar.name)}</div></span>
                <span class="rank-count">${formatNumber(tr.plays)} 次</span>
              </button>
            `;
          })
          .join("")}
      `);
    }

    searchResults.innerHTML = sections.length
      ? sections.join("")
      : `<div class="empty-state" style="margin:0.5rem">沒有找到符合的歌手、專輯、歌曲或日期。</div>`;

    searchResults.querySelectorAll("[data-search-kind]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const { searchKind, searchId } = btn.dataset;
        closeSearch();
        dossier.open(searchKind, searchId);
      });
    });
  }

  function openSearch() {
    searchModal.hidden = false;
    searchInput.value = "";
    renderSearchResults("");
    searchInput.focus();
  }

  function closeSearch() {
    searchModal.hidden = true;
  }

  document.getElementById("open-search-btn")?.addEventListener("click", openSearch);
  document.getElementById("close-search-btn")?.addEventListener("click", closeSearch);
  searchModal?.addEventListener("click", (ev) => {
    if (ev.target === searchModal) closeSearch();
  });
  searchInput?.addEventListener("input", (ev) => renderSearchResults(ev.target.value));

  document.getElementById("open-story-btn")?.addEventListener("click", () => {
    if (!state.ctx) return;
    const period = resolvePeriod(state.ctx, state.periodId);
    story.open(period);
  });

  // Delegated entity/day click handler inside main view
  mainEl.addEventListener("click", (ev) => {
    const trigger = ev.target.closest("[data-open-kind][data-open-id]");
    if (!trigger) return;
    dossier.open(trigger.dataset.openKind, trigger.dataset.openId);
  });

  // Keyboard shortcuts
  document.addEventListener("keydown", (ev) => {
    if (story.isOpen()) {
      if (ev.key === "Escape") story.close();
      else if (ev.key === "ArrowRight" || ev.key === " ") {
        ev.preventDefault();
        story.step(1);
      } else if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        story.step(-1);
      }
      return;
    }
    if (!searchModal.hidden) {
      if (ev.key === "Escape") closeSearch();
      return;
    }
    if (dossier.isOpen()) {
      if (ev.key === "Escape") dossier.close();
      return;
    }

    const activeTag = document.activeElement?.tagName || "";
    const inInput = activeTag === "INPUT" || activeTag === "TEXTAREA" || activeTag === "SELECT";
    if (!inInput && (ev.key === "/" || ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === "k"))) {
      ev.preventDefault();
      openSearch();
    }
  });

  // Load history.json
  try {
    const response = await fetch("./data/history.json");
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const rawData = await response.json();
    state.ctx = prepareDataset(rawData);
  } catch (err) {
    mainEl.innerHTML = `
      <div class="empty-state">
        <h2 class="serif">無法讀取歷史資料</h2>
        <p>${esc(err.message || String(err))}</p>
        <p class="faint">請確認已透過 HTTP 伺服器或 GitHub Pages 檢視，且 data/history.json 已產生。</p>
      </div>
    `;
    return;
  }

  const { meta } = state.ctx;
  if (subtitleEl) {
    const who = meta.username ? `@${meta.username}` : "Listening Archive";
    const span = meta.first_date ? `${meta.first_date} — ${meta.last_date}` : "尚無資料";
    subtitleEl.textContent = `${who} · ${span}`;
  }
  if (footerMetaEl) {
    footerMetaEl.textContent = `統計排除尚未結束的今天（截至 ${meta.completed_through || "—"} · ${meta.timezone || "Asia/Taipei"}）；新發現與重逢僅依保存紀錄計算。`;
  }
  if (footerBuildEl) {
    const commitShort = meta.source_commit && meta.source_commit !== "unknown" ? meta.source_commit.slice(0, 7) : "local";
    footerBuildEl.textContent = `${formatNumber(meta.total_scrobbles)} scrobbles · build ${commitShort}`;
  }

  const actions = {
    openArtist: (id) => dossier.open("artist", id),
    openAlbum: (id) => dossier.open("album", id),
    openTrack: (id) => dossier.open("track", id),
    openDay: (dateStr) => dossier.open("day", dateStr),
    openStory: (periodId) => {
      const p = resolvePeriod(state.ctx, periodId);
      story.open(p);
    },
  };

  function renderCurrentRoute() {
    hideTooltip();
    const parsed = parseHash();
    const period = resolvePeriod(state.ctx, parsed.periodId);
    state.route = parsed.route;
    state.periodId = period.id;

    updateNavChrome(state.route, state.periodId);
    renderPeriodBar(periodBarWrap, periodBar, state.ctx, state.route, state.periodId);

    if (state.route === "chronicle") {
      renderChronicleView(mainEl, state.ctx, actions);
    } else if (state.route === "charts") {
      renderChartsView(mainEl, state.ctx, period);
    } else if (state.route === "archive") {
      renderArchiveView(mainEl, state.ctx);
    } else {
      renderRecapView(mainEl, state.ctx, period, actions);
    }

    window.scrollTo({ top: 0, behavior: "auto" });
  }

  window.addEventListener("hashchange", renderCurrentRoute);
  renderCurrentRoute();

  // Deep-link dossier support (?open=artist:0 or ?open=day:2026-06-21)
  const params = new URLSearchParams(window.location.search);
  const openParam = params.get("open");
  if (openParam && openParam.includes(":")) {
    const [kind, id] = openParam.split(":");
    if (["artist", "album", "track", "day"].includes(kind) && id) {
      dossier.open(kind, id);
    }
  }
}

init();
