import { esc, formatHours, formatNumber, renderArtwork } from "../ui.js";
import { renderMiniSparklineSvg } from "../charts.js";

let activeChronicleTab = "months";

function renderMilestoneCard(ctx, ms) {
  let openAttr = "";
  if (ms.kind === "first_scrobble" || ms.kind === "scrobble_count") {
    if (ms.track_id !== null && ms.track_id !== undefined) {
      openAttr = `data-open-kind="track" data-open-id="${ms.track_id}"`;
    } else if (ms.date) {
      openAttr = `data-open-kind="day" data-open-id="${esc(ms.date)}"`;
    }
  } else if (ms.date) {
    openAttr = `data-open-kind="day" data-open-id="${esc(ms.date)}"`;
  }

  return `
    <button type="button" class="milestone-card" ${openAttr}>
      <div class="milestone-date">${esc(ms.date)}</div>
      <div class="milestone-title">${esc(ms.title)}</div>
      <div class="milestone-detail">${esc(ms.detail)}</div>
    </button>
  `;
}

function renderChapterCards(ctx, items, kindPrefix) {
  if (!items || !items.length) {
    return `<div class="empty-state">這個時間尺度目前沒有已保存的章節。</div>`;
  }

  return `
    <div class="chapter-grid">
      ${items
        .map((ch) => {
          const topArtist = ch.top_artist_id !== null && ch.top_artist_id !== undefined ? ctx.artists[ch.top_artist_id] : null;
          const topTrack = ch.top_track_id !== null && ch.top_track_id !== undefined ? ctx.tracks[ch.top_track_id] : null;
          const periodId = `${kindPrefix}:${ch.id}`;
          const hoursLabel = ch.duration_coverage_pct > 0 ? `${formatHours(ch.hours)} hr` : "—";

          return `
            <article class="chapter-card">
              <div class="chapter-card-top">
                ${renderArtwork(ch.cover_image, ch.label, ch.id, "artwork-md")}
                <div style="min-width:0;flex:1">
                  <div style="display:flex;align-items:center;gap:0.45rem;flex-wrap:wrap">
                    <strong class="serif" style="font-size:1.12rem">${esc(ch.label)}</strong>
                    ${ch.complete ? "" : `<span class="badge badge-accent">進行中</span>`}
                  </div>
                  <div class="tabular faint" style="font-size:0.76rem">${esc(ch.start_date)} ~ ${esc(ch.end_date)}</div>
                </div>
              </div>

              <div class="chapter-card-stats">
                <div>
                  <strong>${formatNumber(ch.scrobbles)}</strong>
                  <span class="faint">播放次數</span>
                </div>
                <div>
                  <strong>${esc(hoursLabel)}</strong>
                  <span class="faint">估計時數</span>
                </div>
                <div>
                  <strong>${ch.active_days} 天</strong>
                  <span class="faint">活躍日數</span>
                </div>
              </div>

              <div style="font-size:0.82rem;color:var(--ink-muted)">
                ${topArtist ? `<div>頭號歌手：<strong>${esc(topArtist.name)}</strong></div>` : ""}
                ${topTrack ? `<div style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">代表曲目：${esc(topTrack.name)}</div>` : ""}
              </div>

              <div>${renderMiniSparklineSvg(ch.daily_sparkline)}</div>

              <div class="chapter-card-actions">
                <a class="btn btn-sm" href="#/recap/${esc(periodId)}">閱讀特刊 →</a>
                <button type="button" class="btn btn-ghost btn-sm" data-story-period="${esc(periodId)}">▶ 故事</button>
              </div>
            </article>
          `;
        })
        .join("")}
    </div>
  `;
}

export function renderChronicleView(container, ctx, actions) {
  if (!ctx.hasData) {
    container.innerHTML = `<div class="empty-state">尚未保存足夠的歷史資料來建立編年史。</div>`;
    return;
  }

  const tabs = [
    { key: "months", prefix: "month", label: `月份特刊 (${ctx.chapters.months.length})` },
    { key: "quarters", prefix: "quarter", label: `季度特刊 (${ctx.chapters.quarters.length})` },
    { key: "weeks", prefix: "week", label: `週報回顧 (${ctx.chapters.weeks.length})` },
    { key: "years", prefix: "year", label: `年度典藏 (${ctx.chapters.years.length})` },
  ];
  const currentTab = tabs.find((t) => t.key === activeChronicleTab) || tabs[0];

  container.innerHTML = `
    <section class="chapter-section">
      <div class="chapter-head">
        <div class="chapter-title-wrap">
          <span class="chapter-index">CHRONICLE / MILESTONES</span>
          <h1 class="chapter-title">音樂歷史編年史</h1>
        </div>
        <p class="chapter-lead">從第一筆紀錄起算，把每一週、每個月、每一季都封存成可隨時翻閱的典藏特刊。</p>
      </div>

      ${
        ctx.milestones.length
          ? `<h2 class="panel-title" style="margin-bottom:0.8rem">歷史里程碑</h2>
             <div class="milestone-rail">
               ${ctx.milestones.map((ms) => renderMilestoneCard(ctx, ms)).join("")}
             </div>`
          : ""
      }

      <div class="tab-bar" role="tablist" aria-label="編年史時期維度">
        ${tabs
          .map(
            (t) => `
            <button type="button" role="tab" aria-selected="${t.key === currentTab.key}" class="chip ${t.key === currentTab.key ? "is-active" : ""}" data-chronicle-tab="${t.key}">
              ${esc(t.label)}
            </button>
          `,
          )
          .join("")}
      </div>

      <div id="chronicle-grid-host">
        ${renderChapterCards(ctx, ctx.chapters[currentTab.key] || [], currentTab.prefix)}
      </div>
    </section>
  `;

  container.querySelectorAll("[data-chronicle-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeChronicleTab = btn.dataset.chronicleTab;
      renderChronicleView(container, ctx, actions);
    });
  });

  container.querySelectorAll("[data-story-period]").forEach((btn) => {
    btn.addEventListener("click", () => {
      actions.openStory(btn.dataset.storyPeriod);
    });
  });
}
