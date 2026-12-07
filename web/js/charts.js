import { esc, formatNumber, hideTooltip, showTooltip } from "./ui.js";
import { parseIsoDate, weekdayLabel } from "./analytics.js";

const SVG_NS = "http://www.w3.org/2000/svg";

function svgEl(tag, attrs = {}, text = "") {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value !== undefined && value !== null) {
      node.setAttribute(key, String(value));
    }
  }
  if (text) node.textContent = text;
  return node;
}

function createChartSvg(width, height, ariaLabel) {
  return svgEl("svg", {
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label": ariaLabel,
  });
}

function attachHover(node, htmlBuilder, onClick = null) {
  node.classList.add("svg-interactive-point");
  node.addEventListener("mouseenter", (ev) => showTooltip(ev, htmlBuilder()));
  node.addEventListener("mousemove", (ev) => showTooltip(ev, htmlBuilder()));
  node.addEventListener("mouseleave", () => hideTooltip());
  if (onClick) {
    node.addEventListener("click", onClick);
  }
}

export function renderCalendarHeatmap(container, ctx, dailySeries, { onSelectDay } = {}) {
  container.innerHTML = "";
  if (!dailySeries || dailySeries.length === 0) {
    container.innerHTML = `<div class="empty-state">此期間尚無足夠每日資料繪製熱力圖。</div>`;
    return;
  }

  const startDt = parseIsoDate(dailySeries[0].date);
  const startDow = (startDt.getUTCDay() + 6) % 7; // Mon=0..Sun=6
  const totalSlots = startDow + dailySeries.length;
  const cols = Math.max(1, Math.ceil(totalSlots / 7));
  const cellSize = cols > 36 ? 13 : 16;
  const gap = 3;
  const step = cellSize + gap;
  const left = 36;
  const top = 26;
  const right = 16;
  const bottom = 26;
  const width = Math.max(360, left + cols * step + right);
  const height = top + 7 * step + bottom;

  const maxCount = Math.max(1, ...dailySeries.map((d) => d.count));
  const svg = createChartSvg(width, height, "聆聽日曆熱度圖");

  const dowLabels = ["一", "", "三", "", "五", "", "日"];
  for (let row = 0; row < 7; row += 1) {
    if (!dowLabels[row]) continue;
    svg.appendChild(
      svgEl(
        "text",
        {
          x: left - 8,
          y: top + row * step + cellSize * 0.78,
          "text-anchor": "end",
          fill: "var(--ink-faint)",
          "font-size": "10",
          "font-family": "var(--font-mono)",
        },
        dowLabels[row],
      ),
    );
  }

  let lastMonth = "";
  dailySeries.forEach((item, idx) => {
    const slot = startDow + idx;
    const col = Math.floor(slot / 7);
    const row = slot % 7;
    const x = left + col * step;
    const y = top + row * step;
    const monthTag = item.date.slice(0, 7);
    if (monthTag !== lastMonth && (row === 0 || idx === 0)) {
      svg.appendChild(
        svgEl(
          "text",
          {
            x,
            y: 16,
            fill: "var(--ink-muted)",
            "font-size": "10",
            "font-family": "var(--font-mono)",
          },
          item.date.slice(5, 7) + "月",
        ),
      );
      lastMonth = monthTag;
    }

    let level = 0;
    if (item.count > 0) {
      const ratio = item.count / maxCount;
      level = ratio > 0.75 ? 4 : ratio > 0.5 ? 3 : ratio > 0.25 ? 2 : 1;
    }
    const rect = svgEl("rect", {
      x,
      y,
      width: cellSize,
      height: cellSize,
      rx: 3,
      fill: `var(--heat-${level})`,
      stroke: "transparent",
    });

    const topTrack = item.topTrackId !== null ? ctx.tracks[item.topTrackId] : null;
    attachHover(
      rect,
      () => `
        <div class="tabular" style="font-weight:700">${esc(item.date)}</div>
        <div>${formatNumber(item.count)} 次播放</div>
        ${topTrack ? `<div class="muted">代表曲：${esc(topTrack.name)}</div>` : ""}
        <div class="faint" style="margin-top:2px;font-size:0.72rem">點擊查看當日完整播放清單</div>
      `,
      item.count > 0 && onSelectDay ? () => onSelectDay(item.date) : null,
    );
    svg.appendChild(rect);
  });

  // Legend
  const legendY = height - 8;
  svg.appendChild(
    svgEl(
      "text",
      { x: left, y: legendY, fill: "var(--ink-faint)", "font-size": "10" },
      "少",
    ),
  );
  for (let lvl = 0; lvl <= 4; lvl += 1) {
    svg.appendChild(
      svgEl("rect", {
        x: left + 18 + lvl * 14,
        y: legendY - 9,
        width: 10,
        height: 10,
        rx: 2,
        fill: `var(--heat-${lvl})`,
      }),
    );
  }
  svg.appendChild(
    svgEl(
      "text",
      { x: left + 92, y: legendY, fill: "var(--ink-faint)", "font-size": "10" },
      "多（可點擊任一有紀錄日期）",
    ),
  );

  container.appendChild(svg);
}

export function renderDailyChart(container, ctx, dailySeries, { onSelectDay } = {}) {
  container.innerHTML = "";
  if (!dailySeries || dailySeries.length === 0) {
    container.innerHTML = `<div class="empty-state">沒有每日播放曲線可顯示。</div>`;
    return;
  }

  const width = 880;
  const height = 270;
  const left = 48;
  const right = 20;
  const top = 26;
  const bottom = 38;
  const plotW = width - left - right;
  const plotH = height - top - bottom;
  const maxY = Math.max(4, ...dailySeries.map((d) => d.count));

  const svg = createChartSvg(width, height, "每日播放量折線圖");

  const defs = svgEl("defs");
  const grad = svgEl("linearGradient", { id: "daily-area-grad", x1: "0", y1: "0", x2: "0", y2: "1" });
  grad.appendChild(svgEl("stop", { offset: "0%", "stop-color": "var(--accent)", "stop-opacity": "0.34" }));
  grad.appendChild(svgEl("stop", { offset: "100%", "stop-color": "var(--accent)", "stop-opacity": "0.02" }));
  defs.appendChild(grad);
  svg.appendChild(defs);

  // Horizontal grid
  for (let i = 0; i <= 4; i += 1) {
    const val = Math.round((maxY * i) / 4);
    const y = top + plotH - (plotH * i) / 4;
    svg.appendChild(svgEl("line", { x1: left, y1: y, x2: width - right, y2: y, stroke: "var(--grid)" }));
    svg.appendChild(
      svgEl(
        "text",
        {
          x: left - 8,
          y: y + 4,
          "text-anchor": "end",
          fill: "var(--ink-faint)",
          "font-size": "11",
          "font-family": "var(--font-mono)",
        },
        String(val),
      ),
    );
  }

  const pts = dailySeries.map((d, idx) => {
    const x = dailySeries.length === 1 ? left + plotW / 2 : left + (plotW * idx) / (dailySeries.length - 1);
    const y = top + plotH - (plotH * d.count) / maxY;
    return { x, y, item: d };
  });

  if (pts.length >= 2) {
    const linePath = pts.map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const areaPath = `${linePath} L${pts[pts.length - 1].x.toFixed(1)},${(top + plotH).toFixed(1)} L${pts[0].x.toFixed(1)},${(top + plotH).toFixed(1)} Z`;
    svg.appendChild(svgEl("path", { d: areaPath, fill: "url(#daily-area-grad)" }));
    svg.appendChild(
      svgEl("path", {
        d: linePath,
        fill: "none",
        stroke: "var(--accent)",
        "stroke-width": "2.2",
        "stroke-linejoin": "round",
      }),
    );
  } else {
    svg.appendChild(
      svgEl("line", {
        x1: pts[0].x,
        y1: top + plotH,
        x2: pts[0].x,
        y2: pts[0].y,
        stroke: "var(--accent)",
        "stroke-width": "6",
        "stroke-linecap": "round",
      }),
    );
  }

  // Peak annotation
  const peak = pts.reduce((best, p) => (p.item.count > best.item.count ? p : best), pts[0]);
  if (peak.item.count > 0) {
    svg.appendChild(
      svgEl("circle", { cx: peak.x, cy: peak.y, r: 4.5, fill: "var(--gold)", stroke: "var(--surface)", "stroke-width": "1.5" }),
    );
    svg.appendChild(
      svgEl(
        "text",
        {
          x: Math.min(width - right - 50, Math.max(left + 50, peak.x)),
          y: Math.max(14, peak.y - 10),
          "text-anchor": "middle",
          fill: "var(--gold)",
          "font-size": "11",
          "font-family": "var(--font-mono)",
        },
        `峰值 ${peak.item.count} (${peak.item.date.slice(5)})`,
      ),
    );
  }

  // X axis labels
  const labelStep = Math.max(1, Math.ceil(pts.length / 7));
  pts.forEach((p, idx) => {
    if (idx % labelStep === 0 || idx === pts.length - 1) {
      svg.appendChild(
        svgEl(
          "text",
          {
            x: p.x,
            y: height - 10,
            "text-anchor": "middle",
            fill: "var(--ink-faint)",
            "font-size": "11",
            "font-family": "var(--font-mono)",
          },
          p.item.date.slice(5),
        ),
      );
    }
  });

  // Hover bars for easy targeting
  const sliceW = Math.max(6, plotW / Math.max(1, pts.length));
  pts.forEach((p) => {
    const hitbox = svgEl("rect", {
      x: p.x - sliceW / 2,
      y: top,
      width: sliceW,
      height: plotH,
      fill: "transparent",
    });
    const topTrack = p.item.topTrackId !== null ? ctx.tracks[p.item.topTrackId] : null;
    attachHover(
      hitbox,
      () => `
        <div class="tabular" style="font-weight:700">${esc(p.item.date)}</div>
        <div>${formatNumber(p.item.count)} 次播放</div>
        ${topTrack ? `<div class="muted">最愛：${esc(topTrack.name)}</div>` : ""}
      `,
      p.item.count > 0 && onSelectDay ? () => onSelectDay(p.item.date) : null,
    );
    svg.appendChild(hitbox);
  });

  container.appendChild(svg);
}

export function renderListeningClock(container, ctx, clock) {
  container.innerHTML = "";
  if (!clock || clock.maxCell === 0) {
    container.innerHTML = `<div class="empty-state">尚無聆聽時段分布資料。</div>`;
    return;
  }

  const width = 820;
  const height = 250;
  const left = 54;
  const top = 28;
  const cellW = 28;
  const cellH = 22;
  const gap = 3;
  const svg = createChartSvg(width, height, "一週音樂作息時段矩陣");

  for (let h = 0; h < 24; h += 2) {
    svg.appendChild(
      svgEl(
        "text",
        {
          x: left + h * (cellW + gap) + cellW / 2,
          y: 16,
          "text-anchor": "middle",
          fill: "var(--ink-faint)",
          "font-size": "10",
          "font-family": "var(--font-mono)",
        },
        String(h).padStart(2, "0"),
      ),
    );
  }

  for (let w = 0; w < 7; w += 1) {
    svg.appendChild(
      svgEl(
        "text",
        {
          x: left - 10,
          y: top + w * (cellH + gap) + cellH * 0.72,
          "text-anchor": "end",
          fill: "var(--ink-muted)",
          "font-size": "11",
        },
        weekdayLabel(w),
      ),
    );
  }

  for (const cell of clock.cells) {
    let lvl = 0;
    if (cell.count > 0) {
      const ratio = cell.count / clock.maxCell;
      lvl = ratio > 0.75 ? 4 : ratio > 0.48 ? 3 : ratio > 0.22 ? 2 : 1;
    }
    const x = left + cell.hour * (cellW + gap);
    const y = top + cell.weekday * (cellH + gap);
    const rect = svgEl("rect", {
      x,
      y,
      width: cellW,
      height: cellH,
      rx: 4,
      fill: `var(--clock-${lvl})`,
    });
    const topArtist = cell.topArtistId !== null ? ctx.artists[cell.topArtistId] : null;
    attachHover(
      rect,
      () => `
        <div style="font-weight:700">${weekdayLabel(cell.weekday)} ${String(cell.hour).padStart(2, "0")}:00–${String(cell.hour).padStart(2, "0")}:59</div>
        <div>${formatNumber(cell.count)} 次播放</div>
        ${topArtist ? `<div class="muted">常聽歌手：${esc(topArtist.name)}</div>` : ""}
      `,
    );
    svg.appendChild(rect);
  }

  const peakDesc = `最活躍時段：${weekdayLabel(clock.peakCell.weekday)} ${String(clock.peakCell.hour).padStart(2, "0")}:00（${clock.peakCell.count} 次）`;
  svg.appendChild(
    svgEl(
      "text",
      { x: left, y: height - 12, fill: "var(--ink-muted)", "font-size": "11" },
      peakDesc,
    ),
  );

  container.appendChild(svg);
}

export function renderArtistTimeline(container, ctx, timeline, { onSelectArtist } = {}) {
  container.innerHTML = "";
  if (!timeline || timeline.topArtists.length === 0) {
    container.innerHTML = `<div class="empty-state">此期間尚無足夠歌手時間線資料。</div>`;
    return;
  }

  const width = 900;
  const height = 340;
  const left = 54;
  const right = 24;
  const stripY = 26;
  const stripH = 26;
  const top = 84;
  const bottom = 40;
  const plotW = width - left - right;
  const plotH = height - top - bottom;
  const bins = timeline.bins;
  const svg = createChartSvg(width, height, "歌手朝代冠軍色帶與 Top 5 排名變化");

  svg.appendChild(
    svgEl(
      "text",
      { x: left, y: 16, fill: "var(--ink-muted)", "font-size": "11", "font-family": "var(--font-mono)" },
      `各期冠軍色帶（${timeline.binLabel}）`,
    ),
  );

  const slotW = plotW / Math.max(1, bins.length);
  timeline.champions.forEach((champ, idx) => {
    const x = left + idx * slotW;
    const fill = champ.artistId !== null ? (timeline.artistColors.get(champ.artistId) || "var(--grid)") : "var(--grid)";
    const rect = svgEl("rect", {
      x,
      y: stripY,
      width: Math.max(2, slotW - 1),
      height: stripH,
      rx: 2,
      fill,
    });
    const artist = champ.artistId !== null ? ctx.artists[champ.artistId] : null;
    attachHover(
      rect,
      () => `
        <div class="tabular" style="font-weight:700">${esc(bins[idx].startDate)} ~ ${esc(bins[idx].endDate)}</div>
        <div>冠軍：${artist ? esc(artist.name) : "無播放"}</div>
        ${artist ? `<div class="muted">${champ.plays} 次播放</div>` : ""}
      `,
      artist && onSelectArtist ? () => onSelectArtist(artist.id) : null,
    );
    svg.appendChild(rect);
  });

  // Rank grid (#1 .. #5, 榜外)
  for (let rank = 1; rank <= 6; rank += 1) {
    const y = top + ((rank - 1) * plotH) / 5;
    svg.appendChild(svgEl("line", { x1: left, y1: y, x2: width - right, y2: y, stroke: "var(--grid)" }));
    svg.appendChild(
      svgEl(
        "text",
        {
          x: left - 10,
          y: y + 4,
          "text-anchor": "end",
          fill: "var(--ink-faint)",
          "font-size": "11",
          "font-family": "var(--font-mono)",
        },
        rank <= 5 ? `#${rank}` : "榜外",
      ),
    );
  }

  const seriesGroups = new Map();
  timeline.topArtists.forEach((series) => {
    const group = svgEl("g", { "data-artist-id": series.artistId });
    const pts = series.points.map((pt, idx) => {
      const x = bins.length === 1 ? left + plotW / 2 : left + (plotW * idx) / (bins.length - 1);
      const y = top + ((pt.rank - 1) * plotH) / 5;
      return { x, y, pt, bin: bins[idx] };
    });

    if (pts.length >= 2) {
      group.appendChild(
        svgEl("polyline", {
          points: pts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" "),
          fill: "none",
          stroke: series.color,
          "stroke-width": "2.8",
          "stroke-linejoin": "round",
          "stroke-linecap": "round",
        }),
      );
    }

    const ar = ctx.artists[series.artistId];
    pts.forEach((p) => {
      const dot = svgEl("circle", {
        cx: p.x,
        cy: p.y,
        r: p.pt.rank <= 5 ? 4 : 2.8,
        fill: series.color,
      });
      attachHover(
        dot,
        () => `
          <div style="font-weight:700">${esc(ar.name)}</div>
          <div class="tabular">${esc(p.bin.startDate)} ~ ${esc(p.bin.endDate)}</div>
          <div>${p.pt.rank <= 5 ? `第 #${p.pt.rank} 名` : "Top 5 榜外"} · ${p.pt.plays} 次</div>
        `,
        onSelectArtist ? () => onSelectArtist(ar.id) : null,
      );
      group.appendChild(dot);
    });

    seriesGroups.set(series.artistId, group);
    svg.appendChild(group);
  });

  // X ticks
  const step = Math.max(1, Math.ceil(bins.length / 8));
  bins.forEach((bin, idx) => {
    if (idx % step === 0 || idx === bins.length - 1) {
      const x = bins.length === 1 ? left + plotW / 2 : left + (plotW * idx) / (bins.length - 1);
      svg.appendChild(
        svgEl(
          "text",
          {
            x,
            y: height - 10,
            "text-anchor": "middle",
            fill: "var(--ink-faint)",
            "font-size": "11",
            "font-family": "var(--font-mono)",
          },
          bin.label,
        ),
      );
    }
  });

  container.appendChild(svg);

  // Interactive legend
  const legend = document.createElement("div");
  legend.className = "chart-legend";
  timeline.topArtists.forEach((series) => {
    const ar = ctx.artists[series.artistId];
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "legend-item";
    btn.innerHTML = `
      <span class="legend-swatch" style="background:${series.color}"></span>
      <span>${esc(ar.name)}</span>
      <span class="tabular faint">${series.totalPlays}次 · ${series.wins}冠</span>
    `;
    btn.addEventListener("mouseenter", () => {
      for (const [aid, g] of seriesGroups.entries()) {
        g.setAttribute("opacity", aid === series.artistId ? "1" : "0.18");
      }
    });
    btn.addEventListener("mouseleave", () => {
      for (const g of seriesGroups.values()) g.setAttribute("opacity", "1");
    });
    if (onSelectArtist) {
      btn.addEventListener("click", () => onSelectArtist(ar.id));
    }
    legend.appendChild(btn);
  });
  container.appendChild(legend);
}

export function renderArtistShift(container, ctx, shift, { onSelectArtist } = {}) {
  container.innerHTML = "";
  if (!shift.canCompare) {
    container.innerHTML = `<div class="empty-state">保存紀錄起點晚於上期比較起點，暫不比較前後期歌手排名變化。</div>`;
    return;
  }
  if (!shift.items.length) {
    container.innerHTML = `<div class="empty-state">目前沒有前後期 Top 5 歌手資料。</div>`;
    return;
  }

  const width = 660;
  const height = 280;
  const leftX = 210;
  const rightX = 450;
  const top = 42;
  const rowGap = 38;
  const svg = createChartSvg(width, height, "歌手換季前後期 Top 5 排名變化");

  svg.appendChild(
    svgEl("text", { x: leftX, y: 20, "text-anchor": "end", fill: "var(--ink-muted)", "font-size": "12", "font-family": "var(--font-mono)" }, "上期 Top 5"),
  );
  svg.appendChild(
    svgEl("text", { x: rightX, y: 20, "text-anchor": "start", fill: "var(--ink-muted)", "font-size": "12", "font-family": "var(--font-mono)" }, "本期 Top 5"),
  );

  const prevRankY = (rank) => top + (rank - 1) * rowGap;
  const curRankY = (rank) => top + (rank - 1) * rowGap;

  shift.items.forEach((item, idx) => {
    const ar = ctx.artists[item.artistId];
    const color = item.currentRank ? SERIES_COLORS[(item.currentRank - 1) % SERIES_COLORS.length] : "var(--ink-faint)";

    if (item.previousRank !== null && item.currentRank !== null) {
      const y1 = prevRankY(item.previousRank);
      const y2 = curRankY(item.currentRank);
      const path = svgEl("path", {
        d: `M${leftX},${y1} C${(leftX + rightX) / 2},${y1} ${(leftX + rightX) / 2},${y2} ${rightX},${y2}`,
        fill: "none",
        stroke: color,
        "stroke-width": "2.6",
        opacity: "0.85",
      });
      svg.appendChild(path);
    }

    if (item.previousRank !== null) {
      const y1 = prevRankY(item.previousRank);
      const label = svgEl(
        "text",
        {
          x: leftX - 10,
          y: y1 + 4,
          "text-anchor": "end",
          fill: item.currentRank ? "var(--ink)" : "var(--ink-faint)",
          "font-size": "12",
        },
        `#${item.previousRank} ${ar.name.slice(0, 18)}${item.currentRank ? "" : " (退出)"}`,
      );
      attachHover(
        label,
        () => `<strong>${esc(ar.name)}</strong><div>上期 #${item.previousRank}（${item.previousPlays}次）→ 本期 ${item.currentRank ? `#${item.currentRank}` : "榜外"}（${item.currentPlays}次）</div>`,
        onSelectArtist ? () => onSelectArtist(ar.id) : null,
      );
      svg.appendChild(label);
      svg.appendChild(svgEl("circle", { cx: leftX, cy: y1, r: 4, fill: color }));
    }

    if (item.currentRank !== null) {
      const y2 = curRankY(item.currentRank);
      const tag = item.previousRank === null ? " [新進]" : "";
      const label = svgEl(
        "text",
        {
          x: rightX + 10,
          y: y2 + 4,
          "text-anchor": "start",
          fill: "var(--ink)",
          "font-size": "12",
          "font-weight": item.previousRank === null ? "700" : "400",
        },
        `#${item.currentRank} ${ar.name.slice(0, 18)}${tag}`,
      );
      attachHover(
        label,
        () => `<strong>${esc(ar.name)}</strong><div>上期 ${item.previousRank ? `#${item.previousRank}` : "榜外"}（${item.previousPlays}次）→ 本期 #${item.currentRank}（${item.currentPlays}次）</div>`,
        onSelectArtist ? () => onSelectArtist(ar.id) : null,
      );
      svg.appendChild(label);
      svg.appendChild(svgEl("circle", { cx: rightX, cy: y2, r: 4.5, fill: color }));
    }
  });

  container.appendChild(svg);
}

export function renderTrackLifelines(container, ctx, lifelines, { onSelectTrack } = {}) {
  container.innerHTML = "";
  if (!lifelines || !lifelines.items.length) {
    container.innerHTML = `<div class="empty-state">尚無足夠歌曲生命線資料。</div>`;
    return;
  }

  const width = 820;
  const rowH = 54;
  const top = 16;
  const height = top + lifelines.items.length * rowH + 28;
  const labelW = 240;
  const right = 24;
  const sparkW = width - labelW - right;
  const bins = lifelines.bins;
  const svg = createChartSvg(width, height, "Top 5 歌曲每週生命線");

  lifelines.items.forEach((item, rIdx) => {
    const tr = ctx.tracks[item.trackId];
    const ar = ctx.artists[tr.artist_id];
    const yBase = top + rIdx * rowH;

    const titleNode = svgEl(
      "text",
      { x: 6, y: yBase + 20, fill: "var(--ink)", "font-size": "13", "font-weight": "600" },
      `${rIdx + 1}. ${tr.name.slice(0, 22)}`,
    );
    attachHover(
      titleNode,
      () => `<strong>${esc(tr.name)}</strong><div class="muted">${esc(ar.name)} · ${item.plays} 次 · ${item.activeDays} 天</div>`,
      onSelectTrack ? () => onSelectTrack(tr.id) : null,
    );
    svg.appendChild(titleNode);
    svg.appendChild(
      svgEl(
        "text",
        { x: 6, y: yBase + 38, fill: "var(--ink-muted)", "font-size": "11" },
        `${ar.name.slice(0, 16)} · ${item.plays}次 / ${item.activeDays}天`,
      ),
    );

    const rowMax = Math.max(1, ...item.values);
    const observedPts = [];
    const unobservedPts = [];

    bins.forEach((bin, bIdx) => {
      const x = bins.length === 1 ? labelW + sparkW / 2 : labelW + (sparkW * bIdx) / (bins.length - 1);
      const val = item.values[bIdx];
      const y = yBase + 40 - (val / rowMax) * 28;
      if (bin.unobserved) {
        unobservedPts.push({ x, y: yBase + 40, val, bin });
      } else {
        observedPts.push({ x, y, val, bin });
      }
    });

    if (unobservedPts.length >= 2) {
      svg.appendChild(
        svgEl("polyline", {
          points: unobservedPts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" "),
          fill: "none",
          stroke: "var(--ink-faint)",
          "stroke-width": "1.5",
          "stroke-dasharray": "4 4",
        }),
      );
    }
    if (observedPts.length >= 2) {
      svg.appendChild(
        svgEl("polyline", {
          points: observedPts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" "),
          fill: "none",
          stroke: item.color,
          "stroke-width": "2.4",
          "stroke-linejoin": "round",
        }),
      );
    }

    observedPts.forEach((p) => {
      const dot = svgEl("circle", {
        cx: p.x,
        cy: p.y,
        r: p.val > 0 ? 3.5 : 2,
        fill: p.val > 0 ? item.color : "var(--grid)",
      });
      attachHover(
        dot,
        () => `
          <div style="font-weight:700">${esc(tr.name)}</div>
          <div class="tabular">${esc(p.bin.startDate)} ~ ${esc(p.bin.endDate)}</div>
          <div>${p.val} 次播放</div>
        `,
        onSelectTrack ? () => onSelectTrack(tr.id) : null,
      );
      svg.appendChild(dot);
    });

    svg.appendChild(svgEl("line", { x1: labelW, y1: yBase + 46, x2: width - right, y2: yBase + 46, stroke: "var(--grid)" }));
  });

  svg.appendChild(
    svgEl(
      "text",
      { x: labelW, y: height - 6, fill: "var(--ink-faint)", "font-size": "10" },
      "每列依該曲峰值獨立縮放；灰色虛線代表早於保存起點、未觀測到的週期",
    ),
  );

  container.appendChild(svg);
}

export function renderTrackRelationship(container, ctx, rel, { onSelectTrack } = {}) {
  container.innerHTML = "";
  if (!rel || !rel.items.length) {
    container.innerHTML = `<div class="empty-state">尚無足夠歌曲關係分布資料。</div>`;
    return;
  }

  const width = 760;
  const height = 340;
  const left = 56;
  const right = 24;
  const top = 28;
  const bottom = 44;
  const plotW = width - left - right;
  const plotH = height - top - bottom;
  const maxX = Math.max(2, ...rel.items.map((i) => i.activeDays));
  const maxY = Math.max(2, ...rel.items.map((i) => i.plays));

  const svg = createChartSvg(width, height, "歌曲關係四象限分布");
  const midX = left + (plotW * rel.medianActive) / maxX;
  const midY = top + plotH - (plotH * rel.medianPlays) / maxY;

  svg.appendChild(svgEl("rect", { x: left, y: top, width: plotW, height: plotH, fill: "none", stroke: "var(--grid)" }));
  svg.appendChild(svgEl("line", { x1: midX, y1: top, x2: midX, y2: top + plotH, stroke: "var(--border-strong)", "stroke-dasharray": "5 5" }));
  svg.appendChild(svgEl("line", { x1: left, y1: midY, x2: left + plotW, y2: midY, stroke: "var(--border-strong)", "stroke-dasharray": "5 5" }));

  const quadLabels = [
    [left + 10, top + 18, "短暫熱戀"],
    [Math.min(width - right - 68, midX + 10), top + 18, "長期陪伴"],
    [left + 10, top + plotH - 10, "偶然想起"],
    [Math.min(width - right - 68, midX + 10), top + plotH - 10, "穩定熟客"],
  ];
  for (const [qx, qy, qText] of quadLabels) {
    svg.appendChild(svgEl("text", { x: qx, y: qy, fill: "var(--ink-faint)", "font-size": "11" }, qText));
  }

  rel.items.forEach((item, idx) => {
    const tr = ctx.tracks[item.trackId];
    const ar = ctx.artists[tr.artist_id];
    const cx = left + (plotW * item.activeDays) / maxX;
    const cy = top + plotH - (plotH * item.plays) / maxY;
    const r = 5 + Math.min(10, Math.sqrt(item.plays) * 1.15);

    const circle = svgEl("circle", {
      cx,
      cy,
      r,
      fill: item.color,
      "fill-opacity": "0.78",
      stroke: "var(--surface)",
      "stroke-width": "1.2",
    });
    attachHover(
      circle,
      () => `
        <div style="font-weight:700">${esc(tr.name)}</div>
        <div class="muted">${esc(ar.name)}</div>
        <div>${item.plays} 次播放 · ${item.activeDays} 個活躍日</div>
        <div style="color:var(--gold);margin-top:2px">${item.quadrant}</div>
      `,
      onSelectTrack ? () => onSelectTrack(tr.id) : null,
    );
    svg.appendChild(circle);

    if (idx < 7) {
      svg.appendChild(
        svgEl(
          "text",
          {
            x: Math.min(width - right - 8, cx + r + 5),
            y: cy + 4,
            fill: "var(--ink-muted)",
            "font-size": "11",
          },
          tr.name.slice(0, 16),
        ),
      );
    }
  });

  svg.appendChild(svgEl("text", { x: left + plotW / 2, y: height - 10, "text-anchor": "middle", fill: "var(--ink-faint)", "font-size": "11" }, "活躍天數 →"));
  svg.appendChild(svgEl("text", { x: 16, y: top + plotH / 2, "text-anchor": "middle", fill: "var(--ink-faint)", "font-size": "11", transform: `rotate(-90 16 ${top + plotH / 2})` }, "播放次數 →"));

  container.appendChild(svg);
}

export function renderBarTimeline(container, monthlySeries) {
  container.innerHTML = "";
  if (!monthlySeries || monthlySeries.length === 0) {
    container.innerHTML = `<div class="empty-state">尚無按月走勢資料。</div>`;
    return;
  }

  const width = 480;
  const height = 150;
  const left = 14;
  const right = 14;
  const top = 16;
  const bottom = 26;
  const plotW = width - left - right;
  const plotH = height - top - bottom;
  const maxVal = Math.max(1, ...monthlySeries.map((m) => m.plays));
  const svg = createChartSvg(width, height, "月度播放分布");

  const slot = plotW / monthlySeries.length;
  const barW = Math.min(32, Math.max(6, slot * 0.68));

  monthlySeries.forEach((m, idx) => {
    const x = left + idx * slot + (slot - barW) / 2;
    const h = (m.plays / maxVal) * plotH;
    const y = top + plotH - h;
    const rect = svgEl("rect", {
      x,
      y: m.plays > 0 ? y : top + plotH - 2,
      width: barW,
      height: m.plays > 0 ? Math.max(3, h) : 2,
      rx: 3,
      fill: m.plays > 0 ? "var(--accent)" : "var(--grid)",
    });
    attachHover(
      rect,
      () => `<div class="tabular">${esc(m.label)}</div><div>${formatNumber(m.plays)} 次播放</div>`,
    );
    svg.appendChild(rect);
    if (monthlySeries.length <= 12 || idx % Math.ceil(monthlySeries.length / 8) === 0) {
      svg.appendChild(
        svgEl(
          "text",
          {
            x: x + barW / 2,
            y: height - 6,
            "text-anchor": "middle",
            fill: "var(--ink-faint)",
            "font-size": "10",
            "font-family": "var(--font-mono)",
          },
          m.shortLabel,
        ),
      );
    }
  });

  container.appendChild(svg);
}

export function renderMiniSparklineSvg(values) {
  if (!values || values.length === 0) return "";
  const w = 180;
  const h = 34;
  const maxVal = Math.max(1, ...values);
  const pts = values.map((v, idx) => {
    const x = values.length === 1 ? w / 2 : (w * idx) / (values.length - 1);
    const y = h - 4 - (v / maxVal) * (h - 8);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  if (values.length === 1) {
    return `<svg viewBox="0 0 ${w} ${h}" width="100%" height="34" aria-hidden="true"><circle cx="${w / 2}" cy="${h / 2}" r="4" fill="var(--accent)"/></svg>`;
  }
  return `<svg viewBox="0 0 ${w} ${h}" width="100%" height="34" aria-hidden="true"><polyline points="${pts.join(" ")}" fill="none" stroke="var(--accent)" stroke-width="2" stroke-linejoin="round"/></svg>`;
}
