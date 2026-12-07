import {
  esc,
  formatHours,
  formatNumber,
  renderArtwork,
  renderVinylShowcase,
} from "../ui.js";
import { computePeriodReport, weekdayLabel } from "../analytics.js";

export function createStoryController({ overlayEl, getCtx, onNavigate }) {
  let slides = [];
  let currentIndex = 0;
  let activePeriodId = "all";

  function isOpen() {
    return !overlayEl.hidden;
  }

  function close() {
    overlayEl.hidden = true;
    overlayEl.innerHTML = "";
    document.body.style.overflow = "";
  }

  function step(delta) {
    const next = currentIndex + delta;
    if (next < 0) return;
    if (next >= slides.length) {
      close();
      return;
    }
    currentIndex = next;
    renderSlide();
  }

  function renderSlide() {
    const slide = slides[currentIndex];
    if (!slide) return;

    overlayEl.innerHTML = `
      <div class="story-shell">
        <div>
          <div class="story-progress" role="progressbar" aria-valuenow="${currentIndex + 1}" aria-valuemin="1" aria-valuemax="${slides.length}">
            ${slides
              .map(
                (_, idx) =>
                  `<div class="story-seg ${idx < currentIndex ? "is-done" : idx === currentIndex ? "is-current" : ""}"></div>`,
              )
              .join("")}
          </div>
          <div class="story-topbar">
            <span>${esc(slide.chapterLabel)} · ${currentIndex + 1} / ${slides.length}</span>
            <button type="button" class="story-btn" id="story-close-btn">結束故事 ESC</button>
          </div>
        </div>

        <div class="story-stage">
          ${slide.html}
        </div>

        <div class="story-controls">
          <button type="button" class="story-btn" id="story-prev-btn" ${currentIndex === 0 ? "disabled" : ""}>← 上一張</button>
          <span style="font-size:0.78rem;color:rgba(245,239,230,0.52)">空白鍵或方向鍵切換</span>
          <button type="button" class="story-btn" id="story-next-btn">${
            currentIndex === slides.length - 1 ? "回到特刊 ✓" : "下一張 →"
          }</button>
        </div>
      </div>
    `;

    overlayEl.querySelector("#story-close-btn")?.addEventListener("click", close);
    overlayEl.querySelector("#story-prev-btn")?.addEventListener("click", () => step(-1));
    overlayEl.querySelector("#story-next-btn")?.addEventListener("click", () => step(1));
    overlayEl.querySelectorAll("[data-story-goto]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const hash = btn.dataset.storyGoto;
        close();
        if (hash && onNavigate) onNavigate(hash);
      });
    });
  }

  function open(period) {
    const ctx = getCtx();
    if (!ctx || !ctx.hasData) return;
    const report = computePeriodReport(ctx, period);
    const { overview, rankings, persona, clock, discoveries, rediscovery, memorableDays } = report;
    activePeriodId = period.id;

    const topArtist = rankings.artists[0] ? ctx.artists[rankings.artists[0].id] : null;
    const topTrack = rankings.tracks[0] ? ctx.tracks[rankings.tracks[0].id] : null;
    const topAlbum = rankings.albums[0] ? ctx.albums[rankings.albums[0].id] : null;
    const coverImg = topTrack?.image || topAlbum?.image || topArtist?.image || "";

    const peakDay = memorableDays[0];
    const focusDay = memorableDays[1];
    const topReunion = rediscovery.reunions[0];

    slides = [
      {
        chapterLabel: period.label,
        html: `
          <div class="story-kicker">RETROSPECTIVE EDITION · ${esc(period.subtitle)}</div>
          <h1 class="story-headline">歡迎翻開你的<br>${esc(period.label)}音樂黑膠盒</h1>
          <div style="margin:1.25rem 0">${renderVinylShowcase(coverImg, period.label, period.id)}</div>
          <p class="story-copy">在這段旅程裡，你共按下 ${formatNumber(overview.scrobbles)} 次播放${
            overview.durationCovered > 0 ? `，累積約 ${formatHours(overview.hours)} 小時聆聽時光` : ""
          }。</p>
        `,
      },
      {
        chapterLabel: "聆聽節奏",
        html: `
          <div class="story-kicker">LISTENING CADENCE</div>
          <div class="story-big-num">${overview.activeDays} 天</div>
          <h2 class="story-headline">與音樂相伴的完整本地日</h2>
          <p class="story-copy">平均每天 ${overview.dailyAverage.toFixed(1)} 次播放，最長連續 ${overview.longestStreak} 天不間斷；最常在 ${weekdayLabel(clock.peakWeekday)} ${String(clock.peakHour).padStart(2, "0")}:00 戴上耳機。</p>
          <div style="margin-top:1.2rem"><span class="badge badge-gold" style="font-size:0.88rem;padding:0.35rem 0.9rem">${esc(persona.tag)}</span></div>
          <p class="story-copy" style="font-size:0.92rem;margin-top:0.5rem">${esc(persona.summary)}</p>
        `,
      },
      {
        chapterLabel: "頭號歌手",
        html: topArtist
          ? `
            <div class="story-kicker">YOUR #1 ARTIST</div>
            <div style="margin:0.8rem 0 1.2rem">${renderVinylShowcase(topArtist.image, topArtist.name, topArtist.key)}</div>
            <h2 class="story-headline">${esc(topArtist.name)}</h2>
            <p class="story-copy">在這段期間陪你度過 ${formatNumber(rankings.artists[0].plays)} 次播放（佔全部 ${Math.round((rankings.artists[0].plays * 100) / Math.max(1, overview.scrobbles))}%），橫跨 ${rankings.artists[0].activeDays} 個日子。</p>
          `
          : `<h2 class="story-headline">沒有歌手資料</h2>`,
      },
      {
        chapterLabel: "Top 5 陣容",
        html: `
          <div class="story-kicker">TOP 5 ARTISTS</div>
          <h2 class="story-headline" style="margin-bottom:1.1rem">最常佔據你耳機的五個名字</h2>
          <div class="story-ticket" style="background:rgba(255,255,255,0.04)">
            ${rankings.artists
              .slice(0, 5)
              .map((item, idx) => {
                const ar = ctx.artists[item.id];
                return `
                  <div style="display:flex;align-items:center;gap:0.75rem;padding:0.48rem 0;border-bottom:1px solid rgba(255,255,255,0.08)">
                    <span class="tabular" style="color:${idx === 0 ? "#C9A25B" : "#D94E3B"};font-weight:700;width:1.6rem">#${idx + 1}</span>
                    ${renderArtwork(ar.image, ar.name, ar.key, "artwork-sm")}
                    <span style="flex:1;text-align:left;font-weight:600">${esc(ar.name)}</span>
                    <span class="tabular" style="color:rgba(245,239,230,0.75)">${formatNumber(item.plays)} 次</span>
                  </div>
                `;
              })
              .join("")}
          </div>
        `,
      },
      {
        chapterLabel: "代表單曲",
        html: topTrack
          ? `
            <div class="story-kicker">MOST PLAYED TRACK</div>
            <div style="margin:0.8rem 0 1.1rem">${renderArtwork(topTrack.image, topTrack.name, topTrack.key, "artwork-lg")}</div>
            <h2 class="story-headline">《${esc(topTrack.name)}》</h2>
            <div class="story-big-num">${formatNumber(rankings.tracks[0].plays)} 次</div>
            <p class="story-copy">來自 ${esc(ctx.artists[topTrack.artist_id].name)}，在這段時間共有 ${rankings.tracks[0].activeDays} 天出現在你的播放清單裡。</p>
          `
          : `<h2 class="story-headline">沒有歌曲資料</h2>`,
      },
      {
        chapterLabel: "探索與重逢",
        html: `
          <div class="story-kicker">DISCOVERIES & REUNIONS</div>
          <h2 class="story-headline">新的遇見與老歌的重逢</h2>
          <div class="story-big-num">+${formatNumber(discoveries.artists.length)}</div>
          <p class="story-copy">位首次出現在資料庫的新歌手，以及 ${formatNumber(discoveries.tracks.length)} 首初見歌曲。</p>
          ${
            topReunion
              ? `<div class="story-ticket" style="margin-top:1.2rem">
                  <div style="font-size:0.74rem;color:#C9A25B;font-family:var(--font-mono)">最久別重逢的一首歌</div>
                  <div style="font-size:1.15rem;font-weight:700;margin:0.25rem 0">《${esc(ctx.tracks[topReunion.trackId].name)}》</div>
                  <div style="font-size:0.86rem;color:rgba(245,239,230,0.75)">相隔 ${topReunion.gapDays} 天後再次於 ${esc(topReunion.returnedDate)} 回歸（本期共 ${topReunion.plays} 次）</div>
                </div>`
              : ""
          }
        `,
      },
      {
        chapterLabel: "難忘時刻",
        html: `
          <div class="story-kicker">MEMORABLE DAYS</div>
          <h2 class="story-headline">寫在日曆上的兩頁故事</h2>
          <div class="story-ticket" style="margin-top:0.8rem">
            ${
              peakDay
                ? `<div style="margin-bottom:0.9rem">
                    <div style="font-size:0.74rem;color:#C9A25B;font-family:var(--font-mono)">最高播放日 · ${esc(peakDay.date)}</div>
                    <div style="font-size:1.25rem;font-weight:700">${esc(peakDay.metric)}</div>
                    <div style="font-size:0.86rem;color:rgba(245,239,230,0.72)">${esc(peakDay.detail)}</div>
                  </div>`
                : ""
            }
            ${
              focusDay
                ? `<div>
                    <div style="font-size:0.74rem;color:#D94E3B;font-family:var(--font-mono)">最專注的一天 · ${esc(focusDay.date)}</div>
                    <div style="font-size:1.2rem;font-weight:700">${esc(focusDay.metric)}</div>
                    <div style="font-size:0.86rem;color:rgba(245,239,230,0.72)">${esc(focusDay.detail)}</div>
                  </div>`
                : ""
            }
          </div>
        `,
      },
      {
        chapterLabel: "典藏票根",
        html: `
          <div class="story-kicker">EDITION RECEIPT</div>
          <div class="story-ticket">
            <div style="display:flex;justify-content:space-between;align-items:baseline;border-bottom:1px dashed rgba(255,255,255,0.2);padding-bottom:0.75rem;margin-bottom:0.9rem">
              <strong class="serif" style="font-size:1.3rem">${esc(period.label)}</strong>
              <span class="tabular" style="font-size:0.78rem;color:#C9A25B">${esc(period.startDate)} ~ ${esc(period.endDate)}</span>
            </div>
            <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:0.75rem;margin-bottom:1rem">
              <div><div class="tabular" style="font-size:1.3rem;font-weight:700">${formatNumber(overview.scrobbles)}</div><div style="font-size:0.74rem;color:rgba(245,239,230,0.65)">總播放</div></div>
              <div><div class="tabular" style="font-size:1.3rem;font-weight:700">${overview.durationCovered > 0 ? `${formatHours(overview.hours)}h` : "—"}</div><div style="font-size:0.74rem;color:rgba(245,239,230,0.65)">估計時數</div></div>
              <div><div class="tabular" style="font-size:1.3rem;font-weight:700">${formatNumber(overview.artists)}</div><div style="font-size:0.74rem;color:rgba(245,239,230,0.65)">歌手數</div></div>
            </div>
            <div style="font-size:0.84rem;line-height:1.65;color:rgba(245,239,230,0.85);border-top:1px dashed rgba(255,255,255,0.2);padding-top:0.75rem">
              ${topArtist ? `<div>頭號歌手：<strong>${esc(topArtist.name)}</strong></div>` : ""}
              ${topAlbum ? `<div>頭號專輯：<strong>${esc(topAlbum.name)}</strong></div>` : ""}
              ${topTrack ? `<div>代表單曲：<strong>${esc(topTrack.name)}</strong></div>` : ""}
              <div>聆聽氣質：<strong style="color:#C9A25B">${esc(persona.tag)}</strong></div>
            </div>
            <div style="margin-top:1rem;display:flex;gap:0.5rem;flex-wrap:wrap">
              <button type="button" class="story-btn" data-story-goto="#/recap/${esc(activePeriodId)}">進入互動特刊</button>
              <button type="button" class="story-btn" data-story-goto="#/chronicle">瀏覽全部章節</button>
            </div>
          </div>
        `,
      },
    ];

    currentIndex = 0;
    overlayEl.hidden = false;
    document.body.style.overflow = "hidden";
    renderSlide();
  }

  return { open, close, step, isOpen };
}
