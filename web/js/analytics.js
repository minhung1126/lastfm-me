const MS_PER_DAY = 86_400_000;
const SERIES_COLORS = [
  "var(--series-1)",
  "var(--series-2)",
  "var(--series-3)",
  "var(--series-4)",
  "var(--series-5)",
  "var(--series-6)",
  "var(--series-7)",
  "var(--series-8)",
];

const WEEKDAY_NAMES = ["週一", "週二", "週三", "週四", "週五", "週六", "週日"];

export function parseIsoDate(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d));
}

export function formatUtcDate(dt) {
  return dt.toISOString().slice(0, 10);
}

export function addDaysIso(iso, deltaDays) {
  const dt = parseIsoDate(iso);
  dt.setUTCDate(dt.getUTCDate() + deltaDays);
  return formatUtcDate(dt);
}

export function diffDays(aIso, bIso) {
  return Math.round((parseIsoDate(aIso).getTime() - parseIsoDate(bIso).getTime()) / MS_PER_DAY);
}

export function weekdayLabel(weekdayIndex) {
  return WEEKDAY_NAMES[weekdayIndex] || "";
}

export function dateOffset(ctx, isoDate) {
  if (!ctx.hasData || !isoDate) return 0;
  return diffDays(isoDate, ctx.firstDate);
}

export function offsetToDate(ctx, offset) {
  if (!ctx.hasData) return "";
  if (offset >= 0 && offset < ctx.dayDates.length) {
    return ctx.dayDates[offset];
  }
  return addDaysIso(ctx.firstDate, offset);
}

export function prepareDataset(data) {
  const meta = data.meta || {};
  const artists = data.artists || [];
  const albums = data.albums || [];
  const tracks = data.tracks || [];
  const events = data.events || [];
  const chapters = data.chapters || { rolling: [], years: [], quarters: [], months: [], weeks: [] };
  const milestones = data.milestones || [];
  const hasData = Boolean(meta.first_date && events.length > 0);

  const dayDates = [];
  const dateToOffset = new Map();
  let totalDays = 0;

  if (hasData) {
    totalDays = diffDays(meta.last_date, meta.first_date) + 1;
    const baseDt = parseIsoDate(meta.first_date);
    for (let i = 0; i < totalDays; i += 1) {
      const dt = new Date(baseDt.getTime() + i * MS_PER_DAY);
      const iso = formatUtcDate(dt);
      dayDates.push(iso);
      dateToOffset.set(iso, i);
    }
  }

  const firstSeenArtist = new Int32Array(artists.length).fill(-1);
  const firstSeenTrack = new Int32Array(tracks.length).fill(-1);
  const eventsByDay = new Map();

  for (let i = 0; i < events.length; i += 1) {
    const [, dayOffset, , , , trackId] = events[i];
    let list = eventsByDay.get(dayOffset);
    if (!list) {
      list = [];
      eventsByDay.set(dayOffset, list);
    }
    list.push(i);

    if (trackId >= 0) {
      const tr = tracks[trackId];
      if (firstSeenTrack[trackId] === -1) {
        firstSeenTrack[trackId] = dayOffset;
      }
      if (tr && firstSeenArtist[tr.artist_id] === -1) {
        firstSeenArtist[tr.artist_id] = dayOffset;
      }
    }
  }

  return {
    raw: data,
    meta,
    hasData,
    firstDate: meta.first_date || "",
    lastDate: meta.last_date || "",
    totalDays,
    dayDates,
    dateToOffset,
    artists,
    albums,
    tracks,
    events,
    eventsByDay,
    firstSeenArtist,
    firstSeenTrack,
    chapters,
    milestones,
  };
}

export function resolvePeriod(ctx, rawPeriodId) {
  const periodId = rawPeriodId || "all";
  const chapters = ctx.chapters;

  if (!ctx.hasData) {
    return {
      id: "all",
      kind: "all",
      label: "全部歷史",
      subtitle: "尚無播放紀錄",
      startDate: ctx.meta.today || "",
      endDate: ctx.meta.completed_through || "",
      startOffset: 0,
      endExclusiveOffset: 0,
      prevStartOffset: 0,
      canCompare: false,
      complete: true,
    };
  }

  if (periodId === "all") {
    return {
      id: "all",
      kind: "all",
      label: "全部保存歷史",
      subtitle: `${ctx.firstDate} 至 ${ctx.lastDate}`,
      startDate: ctx.firstDate,
      endDate: ctx.lastDate,
      startOffset: 0,
      endExclusiveOffset: ctx.totalDays,
      prevStartOffset: -ctx.totalDays,
      canCompare: false,
      complete: true,
    };
  }

  const [kind, slug] = periodId.split(":");
  if (kind === "rolling") {
    const match = (chapters.rolling || []).find((item) => item.id === slug);
    if (match) {
      const startOffset = dateOffset(ctx, match.start_date);
      const endExclusiveOffset = dateOffset(ctx, match.end_date) + 1;
      const span = endExclusiveOffset - startOffset;
      const prevStartOffset = startOffset - span;
      return {
        id: periodId,
        kind: "rolling",
        label: match.label,
        subtitle: `${match.start_date} 至 ${match.end_date}`,
        startDate: match.start_date,
        endDate: match.end_date,
        startOffset,
        endExclusiveOffset,
        prevStartOffset,
        canCompare: prevStartOffset >= 0,
        complete: true,
      };
    }
  }

  const bucketMap = {
    year: chapters.years || [],
    quarter: chapters.quarters || [],
    month: chapters.months || [],
    week: chapters.weeks || [],
  };
  if (kind in bucketMap) {
    const match = bucketMap[kind].find((item) => item.id === slug);
    if (match) {
      const startOffset = dateOffset(ctx, match.start_date);
      const endExclusiveOffset = dateOffset(ctx, match.end_date) + 1;
      const span = endExclusiveOffset - startOffset;
      const prevStartOffset = startOffset - span;
      return {
        id: periodId,
        kind,
        label: match.label,
        subtitle: `${match.start_date} 至 ${match.end_date}${match.complete ? "" : "（進行中）"}`,
        startDate: match.start_date,
        endDate: match.end_date,
        startOffset,
        endExclusiveOffset,
        prevStartOffset,
        canCompare: prevStartOffset >= 0,
        complete: Boolean(match.complete),
      };
    }
  }

  return resolvePeriod(ctx, "all");
}

function longestStreakFromOffsets(dayOffsetSet) {
  const sorted = Array.from(dayOffsetSet).sort((a, b) => a - b);
  let longest = 0;
  let current = 0;
  let prev = null;
  for (const d of sorted) {
    current = prev !== null && d === prev + 1 ? current + 1 : 1;
    if (current > longest) longest = current;
    prev = d;
  }
  return longest;
}

function createBins(ctx, startOffset, endExclusiveOffset) {
  const days = Math.max(1, endExclusiveOffset - startOffset);
  const bins = [];
  let binLabel = "每 7 天";

  if (days <= 14) {
    binLabel = "每日";
    for (let cursor = startOffset; cursor < endExclusiveOffset; cursor += 1) {
      bins.push({
        startOffset: cursor,
        endOffset: cursor + 1,
        startDate: offsetToDate(ctx, cursor),
        endDate: offsetToDate(ctx, cursor),
        label: offsetToDate(ctx, cursor).slice(5),
      });
    }
  } else if (days <= 120) {
    binLabel = "每 7 天";
    for (let cursor = startOffset; cursor < endExclusiveOffset; cursor += 7) {
      const endOff = Math.min(endExclusiveOffset, cursor + 7);
      bins.push({
        startOffset: cursor,
        endOffset: endOff,
        startDate: offsetToDate(ctx, cursor),
        endDate: offsetToDate(ctx, endOff - 1),
        label: offsetToDate(ctx, cursor).slice(5),
      });
    }
  } else {
    binLabel = "每月";
    let cursorDate = parseIsoDate(offsetToDate(ctx, startOffset));
    const endDate = parseIsoDate(offsetToDate(ctx, endExclusiveOffset));
    while (cursorDate < endDate) {
      const y = cursorDate.getUTCFullYear();
      const m = cursorDate.getUTCMonth();
      const nextMonth = new Date(Date.UTC(y, m + 1, 1));
      const binEndDate = nextMonth < endDate ? nextMonth : endDate;
      const bStartOff = dateOffset(ctx, formatUtcDate(cursorDate));
      const bEndOff = dateOffset(ctx, formatUtcDate(binEndDate));
      bins.push({
        startOffset: bStartOff,
        endOffset: bEndOff,
        startDate: formatUtcDate(cursorDate),
        endDate: formatUtcDate(new Date(binEndDate.getTime() - MS_PER_DAY)),
        label: `${y}-${String(m + 1).padStart(2, "0")}`,
      });
      cursorDate = binEndDate;
    }
  }

  return { bins, binLabel };
}

function findBinIndex(dayOffset, bins) {
  for (let i = 0; i < bins.length; i += 1) {
    if (dayOffset >= bins[i].startOffset && dayOffset < bins[i].endOffset) {
      return i;
    }
  }
  return -1;
}

function classifyPersona(overview, clock) {
  if (overview.scrobbles === 0) {
    return { tag: "等待開箱", summary: "這個時間窗尚未留下播放軌跡。" };
  }
  const lateNight = clock.hoursSlice(0, 5) + clock.hoursSlice(22, 24);
  const lateShare = lateNight / overview.scrobbles;
  if (overview.replayRate >= 72 && overview.tracks <= 60) {
    return { tag: "單曲循環派", summary: `重播率高達 ${overview.replayRate}%，偏好反覆沉浸於少數愛歌。` };
  }
  if (lateShare >= 0.34) {
    return { tag: "深夜聆聽者", summary: `超過 ${(lateShare * 100).toFixed(0)}% 的播放落在夜晚與凌晨時分。` };
  }
  if (overview.status.first / overview.scrobbles >= 0.25) {
    return { tag: "探索開拓者", summary: "本期持續接觸新歌手與陌生曲目，曲庫顯著擴張。" };
  }
  if (overview.longestStreak >= 7) {
    return { tag: "日常陪伴派", summary: `連續 ${overview.longestStreak} 天讓音樂陪在身邊，節奏相當穩定。` };
  }
  return { tag: "平衡典藏派", summary: "在熟悉愛歌與新嘗試之間保持著從容的聆聽比例。" };
}

function buildNarrative(ctx, period, overview, topArtist, topTrack, persona) {
  if (overview.scrobbles === 0) {
    return `${period.label}（${period.subtitle}）在保存紀錄中沒有任何完整本地日播放資料。`;
  }
  const parts = [];
  parts.push(
    `在${period.label}（${period.startDate} 至 ${period.endDate}）裡，你累計留下 ${overview.scrobbles.toLocaleString("en-US")} 次播放，跨越 ${overview.activeDays} 個有聽歌的日子。`,
  );
  if (overview.durationCovered > 0) {
    parts.push(
      `依已知曲長估算約 ${overview.hours.toFixed(1)} 小時（曲長涵蓋率 ${overview.durationCoveragePct.toFixed(1)}%）。`,
    );
  }
  if (topArtist && topTrack) {
    const ar = ctx.artists[topArtist.id];
    const tr = ctx.tracks[topTrack.id];
    const arShare = Math.round((topArtist.plays * 100) / overview.scrobbles);
    parts.push(
      `這段時間的代表聲音來自「${ar.name}」（${topArtist.plays} 次，佔 ${arShare}%），單曲《${tr.name}》則被重播了 ${topTrack.plays} 次。`,
    );
  }
  if (overview.canCompare) {
    if (overview.delta > 0) {
      parts.push(`與緊接之前等長區間相比，播放量增加了 ${overview.delta} 次。`);
    } else if (overview.delta < 0) {
      parts.push(`與緊接之前等長區間相比，播放量減少了 ${Math.abs(overview.delta)} 次。`);
    } else {
      parts.push("播放總量與上一個等長區間完全持平。");
    }
  }
  parts.push(`整體呈現「${persona.tag}」氣質。`);
  return parts.join("");
}

export function computePeriodReport(ctx, period) {
  const { startOffset, endExclusiveOffset, prevStartOffset, canCompare } = period;
  const { artists, albums, tracks, events } = ctx;

  const currentTrackCounts = new Map();
  const currentArtistCounts = new Map();
  const currentAlbumCounts = new Map();
  const currentTrackDays = new Map();
  const currentArtistDays = new Map();
  const currentAlbumDays = new Map();
  const activeDaySet = new Set();
  const dayCounts = new Map();
  const dayTrackCounts = new Map();

  let currentTotal = 0;
  let durationCovered = 0;
  let totalMs = 0;
  let rankedAlbumTotal = 0;

  const prevTrackCounts = new Map();
  const prevArtistCounts = new Map();
  let prevTotal = 0;

  const prevTrackLastDay = new Map();
  const statusCounts = { first: 0, reunion: 0, familiar: 0 };

  // Also collect data for clock (7x24), memorable days, and rediscovery
  const clockGrid = Array.from({ length: 7 }, () =>
    Array.from({ length: 24 }, () => ({ count: 0, artistCounts: new Map() })),
  );
  const periodDayIndices = new Map();
  const firstPeriodTrackDay = new Map();
  const comebackByDay = new Map();

  // Single chronological pass over all events up to endExclusiveOffset
  for (let i = 0; i < events.length; i += 1) {
    const ev = events[i];
    const [, dayOffset, hour, , weekday, trackId] = ev;
    if (dayOffset >= endExclusiveOffset) break;

    if (canCompare && dayOffset >= prevStartOffset && dayOffset < startOffset) {
      prevTotal += 1;
      if (trackId >= 0) {
        prevTrackCounts.set(trackId, (prevTrackCounts.get(trackId) || 0) + 1);
        const aid = tracks[trackId].artist_id;
        prevArtistCounts.set(aid, (prevArtistCounts.get(aid) || 0) + 1);
      }
    }

    const prevSeenDay = trackId >= 0 ? prevTrackLastDay.get(trackId) : undefined;

    if (dayOffset >= startOffset && dayOffset < endExclusiveOffset) {
      currentTotal += 1;
      activeDaySet.add(dayOffset);
      dayCounts.set(dayOffset, (dayCounts.get(dayOffset) || 0) + 1);

      let pList = periodDayIndices.get(dayOffset);
      if (!pList) {
        pList = [];
        periodDayIndices.set(dayOffset, pList);
      }
      pList.push(i);

      clockGrid[weekday][hour].count += 1;

      if (trackId >= 0) {
        const tr = tracks[trackId];
        const aid = tr.artist_id;
        const alid = tr.album_id;

        // Listening status
        if (prevSeenDay === undefined) {
          statusCounts.first += 1;
        } else if (dayOffset - prevSeenDay >= 90) {
          statusCounts.reunion += 1;
        } else {
          statusCounts.familiar += 1;
        }

        if (prevSeenDay !== undefined) {
          const gap = dayOffset - prevSeenDay;
          comebackByDay.set(dayOffset, Math.max(comebackByDay.get(dayOffset) || 0, gap));
        }
        if (!firstPeriodTrackDay.has(trackId)) {
          firstPeriodTrackDay.set(trackId, dayOffset);
        }

        if (tr.duration_ms > 0) {
          totalMs += tr.duration_ms;
          durationCovered += 1;
        }

        currentTrackCounts.set(trackId, (currentTrackCounts.get(trackId) || 0) + 1);
        currentArtistCounts.set(aid, (currentArtistCounts.get(aid) || 0) + 1);

        let tdMap = dayTrackCounts.get(dayOffset);
        if (!tdMap) {
          tdMap = new Map();
          dayTrackCounts.set(dayOffset, tdMap);
        }
        tdMap.set(trackId, (tdMap.get(trackId) || 0) + 1);

        const cCellArtists = clockGrid[weekday][hour].artistCounts;
        cCellArtists.set(aid, (cCellArtists.get(aid) || 0) + 1);

        let tDays = currentTrackDays.get(trackId);
        if (!tDays) { tDays = new Set(); currentTrackDays.set(trackId, tDays); }
        tDays.add(dayOffset);

        let aDays = currentArtistDays.get(aid);
        if (!aDays) { aDays = new Set(); currentArtistDays.set(aid, aDays); }
        aDays.add(dayOffset);

        if (alid >= 0) {
          rankedAlbumTotal += 1;
          currentAlbumCounts.set(alid, (currentAlbumCounts.get(alid) || 0) + 1);
          let alDays = currentAlbumDays.get(alid);
          if (!alDays) { alDays = new Set(); currentAlbumDays.set(alid, alDays); }
          alDays.add(dayOffset);
        }
      }
    }

    if (trackId >= 0) {
      prevTrackLastDay.set(trackId, dayOffset);
    }
  }

  // Sort rankings cleanly with stable key tie-breakers
  const rankTracks = Array.from(currentTrackCounts.entries())
    .sort((a, b) => b[1] - a[1] || tracks[a[0]].key.localeCompare(tracks[b[0]].key))
    .map(([id, plays]) => ({
      id,
      plays,
      activeDays: currentTrackDays.get(id)?.size || 0,
      hours: (plays * (tracks[id].duration_ms || 0)) / 3_600_000,
    }));

  const rankAlbums = Array.from(currentAlbumCounts.entries())
    .sort((a, b) => b[1] - a[1] || albums[a[0]].key.localeCompare(albums[b[0]].key))
    .map(([id, plays]) => ({
      id,
      plays,
      activeDays: currentAlbumDays.get(id)?.size || 0,
    }));

  const rankArtists = Array.from(currentArtistCounts.entries())
    .sort((a, b) => b[1] - a[1] || artists[a[0]].key.localeCompare(artists[b[0]].key))
    .map(([id, plays]) => ({
      id,
      plays,
      activeDays: currentArtistDays.get(id)?.size || 0,
    }));

  const visibleStartOffset = Math.max(startOffset, 0);
  const visibleDays = Math.max(1, endExclusiveOffset - visibleStartOffset);
  const uniqueTrackCount = currentTrackCounts.size;
  const replayRate = currentTotal > 0 ? Math.round(((currentTotal - uniqueTrackCount) * 100) / currentTotal) : 0;
  const durationCoveragePct = currentTotal > 0 ? (durationCovered * 100) / currentTotal : 0;
  const delta = currentTotal - prevTotal;
  const deltaPct = canCompare && prevTotal > 0 ? (delta * 100) / prevTotal : null;

  // Clock summary
  let peakCell = { weekday: 0, hour: 0, count: 0 };
  const hourTotals = new Array(24).fill(0);
  const weekdayTotals = new Array(7).fill(0);
  const clockCells = [];
  for (let w = 0; w < 7; w += 1) {
    for (let h = 0; h < 24; h += 1) {
      const cell = clockGrid[w][h];
      hourTotals[h] += cell.count;
      weekdayTotals[w] += cell.count;
      let topArtistId = null;
      let topArtistCount = 0;
      for (const [aid, cnt] of cell.artistCounts.entries()) {
        if (cnt > topArtistCount || (cnt === topArtistCount && topArtistId !== null && artists[aid].key < artists[topArtistId].key)) {
          topArtistId = aid;
          topArtistCount = cnt;
        }
      }
      if (cell.count > peakCell.count) {
        peakCell = { weekday: w, hour: h, count: cell.count };
      }
      clockCells.push({
        weekday: w,
        hour: h,
        count: cell.count,
        topArtistId,
      });
    }
  }
  const peakHour = hourTotals.indexOf(Math.max(...hourTotals));
  const peakWeekday = weekdayTotals.indexOf(Math.max(...weekdayTotals));

  const clockSummary = {
    cells: clockCells,
    maxCell: peakCell.count,
    peakCell,
    peakHour,
    peakWeekday,
    hoursSlice(startHour, endHour) {
      let sum = 0;
      for (let h = startHour; h < endHour; h += 1) sum += hourTotals[h];
      return sum;
    },
  };

  const overview = {
    scrobbles: currentTotal,
    prevScrobbles: prevTotal,
    canCompare,
    delta,
    deltaPct,
    visibleDays,
    dailyAverage: currentTotal / visibleDays,
    activeDays: activeDaySet.size,
    longestStreak: longestStreakFromOffsets(activeDaySet),
    artists: rankArtists.length,
    albums: rankAlbums.length,
    tracks: rankTracks.length,
    replayRate,
    hours: totalMs / 3_600_000,
    durationCovered,
    durationCoveragePct,
    status: statusCounts,
  };

  const persona = classifyPersona(overview, clockSummary);
  const narrative = buildNarrative(ctx, period, overview, rankArtists[0], rankTracks[0], persona);

  // Daily Series
  const dailySeries = [];
  for (let dOff = visibleStartOffset; dOff < endExclusiveOffset; dOff += 1) {
    const count = dayCounts.get(dOff) || 0;
    const tdMap = dayTrackCounts.get(dOff);
    let topTrackId = null;
    if (tdMap) {
      let bestCnt = -1;
      for (const [tid, cnt] of tdMap.entries()) {
        if (cnt > bestCnt || (cnt === bestCnt && topTrackId !== null && tracks[tid].key < tracks[topTrackId].key)) {
          topTrackId = tid;
          bestCnt = cnt;
        }
      }
    }
    dailySeries.push({
      dayOffset: dOff,
      date: offsetToDate(ctx, dOff),
      count,
      topTrackId,
    });
  }

  // Artist Timeline (champion strip + top 5 ranks)
  const { bins, binLabel } = createBins(ctx, visibleStartOffset, endExclusiveOffset);
  const binArtistCounts = bins.map(() => new Map());
  for (const [dOff, evIndices] of periodDayIndices.entries()) {
    const bIdx = findBinIndex(dOff, bins);
    if (bIdx === -1) continue;
    for (const evIdx of evIndices) {
      const tid = events[evIdx][5];
      if (tid < 0) continue;
      const aid = tracks[tid].artist_id;
      binArtistCounts[bIdx].set(aid, (binArtistCounts[bIdx].get(aid) || 0) + 1);
    }
  }
  const top5ArtistIds = rankArtists.slice(0, 5).map((r) => r.id);
  const champions = [];
  const artistSeries = new Map(top5ArtistIds.map((aid) => [aid, []]));
  const winCounts = new Map();

  for (let bIdx = 0; bIdx < bins.length; bIdx += 1) {
    const countsMap = binArtistCounts[bIdx];
    const ranked = Array.from(countsMap.entries()).sort(
      (a, b) => b[1] - a[1] || artists[a[0]].key.localeCompare(artists[b[0]].key),
    );
    const champId = ranked.length ? ranked[0][0] : null;
    champions.push({
      binIndex: bIdx,
      dateLabel: bins[bIdx].startDate,
      artistId: champId,
      plays: ranked.length ? ranked[0][1] : 0,
    });
    if (champId !== null) {
      winCounts.set(champId, (winCounts.get(champId) || 0) + 1);
    }
    const posMap = new Map(ranked.map(([aid], idx) => [aid, idx + 1]));
    for (const aid of top5ArtistIds) {
      artistSeries.get(aid).push({
        binIndex: bIdx,
        rank: Math.min(6, posMap.get(aid) || 6),
        plays: countsMap.get(aid) || 0,
      });
    }
  }

  let longestDynastyArtistId = null;
  let longestDynastyRun = 0;
  let curChampId = null;
  let curRun = 0;
  for (const ch of champions) {
    if (ch.artistId !== null && ch.artistId === curChampId) {
      curRun += 1;
    } else if (ch.artistId !== null) {
      curChampId = ch.artistId;
      curRun = 1;
    } else {
      curChampId = null;
      curRun = 0;
    }
    if (curRun > longestDynastyRun) {
      longestDynastyArtistId = curChampId;
      longestDynastyRun = curRun;
    }
  }

  const colorPaletteOrder = [
    ...top5ArtistIds,
    ...champions.map((c) => c.artistId).filter((id) => id !== null && !top5ArtistIds.includes(id)),
  ];
  const artistColors = new Map();
  let cIdx = 0;
  for (const aid of colorPaletteOrder) {
    if (!artistColors.has(aid)) {
      artistColors.set(aid, SERIES_COLORS[cIdx % SERIES_COLORS.length]);
      cIdx += 1;
    }
  }

  const artistTimeline = {
    bins,
    binLabel,
    champions,
    topArtists: top5ArtistIds.map((aid) => ({
      artistId: aid,
      totalPlays: currentArtistCounts.get(aid) || 0,
      wins: winCounts.get(aid) || 0,
      color: artistColors.get(aid),
      points: artistSeries.get(aid),
    })),
    artistColors,
    longestDynasty: longestDynastyArtistId !== null
      ? { artistId: longestDynastyArtistId, run: longestDynastyRun }
      : null,
  };

  // Artist Shift (Slope Chart)
  let artistShift = { canCompare, items: [] };
  if (canCompare) {
    const prevRankedArtists = Array.from(prevArtistCounts.entries())
      .sort((a, b) => b[1] - a[1] || artists[a[0]].key.localeCompare(artists[b[0]].key))
      .slice(0, 5)
      .map(([id]) => id);
    const curTop5 = top5ArtistIds;
    const unionIds = Array.from(new Set([...curTop5, ...prevRankedArtists]));
    artistShift = {
      canCompare: true,
      items: unionIds.map((aid) => ({
        artistId: aid,
        currentPlays: currentArtistCounts.get(aid) || 0,
        previousPlays: prevArtistCounts.get(aid) || 0,
        currentRank: curTop5.includes(aid) ? curTop5.indexOf(aid) + 1 : null,
        previousRank: prevRankedArtists.includes(aid) ? prevRankedArtists.indexOf(aid) + 1 : null,
      })),
    };
  }

  // Obsessions (Positive Delta vs previous equal period)
  let obsessions = { canCompare, items: [] };
  if (canCompare) {
    const items = [];
    for (const [tid, curCount] of currentTrackCounts.entries()) {
      const prevCount = prevTrackCounts.get(tid) || 0;
      if (curCount > prevCount) {
        items.push({
          trackId: tid,
          current: curCount,
          previous: prevCount,
          delta: curCount - prevCount,
        });
      }
    }
    items.sort((a, b) => b.delta - a.delta || b.current - a.current || tracks[a.trackId].key.localeCompare(tracks[b.trackId].key));
    obsessions = { canCompare: true, items: items.slice(0, 10) };
  }

  // Discoveries (first seen in all history within [startOffset, endExclusiveOffset))
  const discoveredArtists = [];
  for (const r of rankArtists) {
    const firstOff = ctx.firstSeenArtist[r.id];
    if (firstOff >= visibleStartOffset && firstOff < endExclusiveOffset) {
      discoveredArtists.push({
        artistId: r.id,
        plays: r.plays,
        firstDate: offsetToDate(ctx, firstOff),
      });
    }
  }
  const discoveredTracks = [];
  for (const r of rankTracks) {
    const firstOff = ctx.firstSeenTrack[r.id];
    if (firstOff >= visibleStartOffset && firstOff < endExclusiveOffset) {
      discoveredTracks.push({
        trackId: r.id,
        plays: r.plays,
        firstDate: offsetToDate(ctx, firstOff),
      });
    }
  }

  // Track Lifelines (Top 5 tracks, 7-day bins from startOffset to endExclusiveOffset)
  const lifelineBins = [];
  for (let cursor = startOffset; cursor < endExclusiveOffset; cursor += 7) {
    const bEnd = Math.min(endExclusiveOffset, cursor + 7);
    lifelineBins.push({
      startOffset: cursor,
      endOffset: bEnd,
      startDate: offsetToDate(ctx, cursor),
      endDate: offsetToDate(ctx, bEnd - 1),
      unobserved: bEnd <= 0,
    });
  }
  const lifelineTopIds = rankTracks.slice(0, 5).map((r) => r.id);
  const lifelineSeries = new Map(lifelineTopIds.map((tid) => [tid, new Array(lifelineBins.length).fill(0)]));
  for (const [dOff, evIndices] of periodDayIndices.entries()) {
    const idx = Math.floor((dOff - startOffset) / 7);
    if (idx < 0 || idx >= lifelineBins.length) continue;
    for (const evIdx of evIndices) {
      const tid = events[evIdx][5];
      const arr = lifelineSeries.get(tid);
      if (arr) arr[idx] += 1;
    }
  }
  const trackLifelines = {
    bins: lifelineBins,
    items: lifelineTopIds.map((tid, idx) => ({
      trackId: tid,
      plays: currentTrackCounts.get(tid) || 0,
      activeDays: currentTrackDays.get(tid)?.size || 0,
      values: lifelineSeries.get(tid),
      color: SERIES_COLORS[idx % SERIES_COLORS.length],
    })),
  };

  // Track Relationship (Top 24 tracks: activeDays vs plays)
  const relCandidates = rankTracks.slice(0, 24);
  let medianActive = 0;
  let medianPlays = 0;
  if (relCandidates.length > 0) {
    const sortedX = relCandidates.map((r) => r.activeDays).sort((a, b) => a - b);
    const sortedY = relCandidates.map((r) => r.plays).sort((a, b) => a - b);
    const mid = Math.floor(relCandidates.length / 2);
    medianActive = relCandidates.length % 2 ? sortedX[mid] : (sortedX[mid - 1] + sortedX[mid]) / 2;
    medianPlays = relCandidates.length % 2 ? sortedY[mid] : (sortedY[mid - 1] + sortedY[mid]) / 2;
  }
  const trackRelationships = {
    medianActive,
    medianPlays,
    items: relCandidates.map((r, idx) => ({
      trackId: r.id,
      plays: r.plays,
      activeDays: r.activeDays,
      color: SERIES_COLORS[idx % SERIES_COLORS.length],
      quadrant:
        r.plays >= medianPlays
          ? (r.activeDays >= medianActive ? "長期陪伴" : "短暫熱戀")
          : (r.activeDays >= medianActive ? "穩定熟客" : "偶然想起"),
    })),
  };

  // Rediscovery: Reunions (>= 14 days gap before period) & Forgotten Favorites (top 20 in first 3/4 missing in last 1/4)
  const lastBeforePeriod = new Map();
  for (let i = 0; i < events.length; i += 1) {
    const [, dayOffset, , , , trackId] = events[i];
    if (dayOffset >= startOffset) break;
    if (trackId >= 0) {
      lastBeforePeriod.set(trackId, dayOffset);
    }
  }
  const reunions = [];
  for (const [tid, firstInPeriod] of firstPeriodTrackDay.entries()) {
    const prevDay = lastBeforePeriod.get(tid);
    if (prevDay === undefined) continue;
    const gap = firstInPeriod - prevDay;
    if (gap >= 14) {
      reunions.push({
        trackId: tid,
        gapDays: gap,
        plays: currentTrackCounts.get(tid) || 0,
        previousDate: offsetToDate(ctx, prevDay),
        returnedDate: offsetToDate(ctx, firstInPeriod),
      });
    }
  }
  reunions.sort((a, b) => b.gapDays - a.gapDays || b.plays - a.plays || tracks[a.trackId].key.localeCompare(tracks[b.trackId].key));

  const periodSpan = Math.max(1, endExclusiveOffset - visibleStartOffset);
  const recentDays = Math.max(1, Math.round(periodSpan / 4));
  const cutoffOffset = endExclusiveOffset - recentDays;
  const earlierCounts = new Map();
  const earlierLastDay = new Map();
  const recentTrackSet = new Set();
  for (const [dOff, evIndices] of periodDayIndices.entries()) {
    for (const evIdx of evIndices) {
      const tid = events[evIdx][5];
      if (tid < 0) continue;
      if (dOff < cutoffOffset) {
        earlierCounts.set(tid, (earlierCounts.get(tid) || 0) + 1);
        earlierLastDay.set(tid, Math.max(earlierLastDay.get(tid) ?? -1, dOff));
      } else {
        recentTrackSet.add(tid);
      }
    }
  }
  const earlierTop20 = Array.from(earlierCounts.entries())
    .sort((a, b) => b[1] - a[1] || tracks[a[0]].key.localeCompare(tracks[b[0]].key))
    .slice(0, 20);
  const forgotten = earlierTop20
    .filter(([tid]) => !recentTrackSet.has(tid))
    .map(([tid, count]) => ({
      trackId: tid,
      earlierPlays: count,
      lastDate: offsetToDate(ctx, earlierLastDay.get(tid)),
    }))
    .slice(0, 8);

  // Memorable Days (5 postcards)
  const memorableDays = [];
  if (periodDayIndices.size > 0) {
    const sortedActiveOffsets = Array.from(periodDayIndices.keys()).sort((a, b) => a - b);
    const totalDay = sortedActiveOffsets.reduce((best, d) =>
      (periodDayIndices.get(d).length > periodDayIndices.get(best).length ? d : best), sortedActiveOffsets[0]);

    const focusScores = new Map();
    const discoveryScores = new Map();
    const immersionScores = new Map();

    for (const dOff of sortedActiveOffsets) {
      const evList = periodDayIndices.get(dOff);
      const tdMap = dayTrackCounts.get(dOff);
      let topTid = null;
      let topTCount = 0;
      if (tdMap) {
        for (const [tid, cnt] of tdMap.entries()) {
          if (cnt > topTCount || (cnt === topTCount && topTid !== null && tracks[tid].key < tracks[topTid].key)) {
            topTid = tid;
            topTCount = cnt;
          }
        }
        if (topTid !== null) {
          focusScores.set(dOff, { ratio: topTCount / evList.length, count: topTCount, trackId: topTid, total: evList.length });
        }
      }

      const discArtists = new Set();
      let bestStreak = 0;
      let bestAlbumId = -1;
      let curAlbumId = -1;
      let curStreak = 0;
      for (const evIdx of evList) {
        const tid = events[evIdx][5];
        if (tid < 0) {
          curAlbumId = -1;
          curStreak = 0;
          continue;
        }
        const tr = tracks[tid];
        if (ctx.firstSeenArtist[tr.artist_id] === dOff) {
          discArtists.add(tr.artist_id);
        }
        const alid = tr.album_id;
        if (alid >= 0 && alid === curAlbumId) {
          curStreak += 1;
        } else if (alid >= 0) {
          curAlbumId = alid;
          curStreak = 1;
        } else {
          curAlbumId = -1;
          curStreak = 0;
        }
        if (curStreak > bestStreak && alid >= 0) {
          bestStreak = curStreak;
          bestAlbumId = alid;
        }
      }
      discoveryScores.set(dOff, discArtists.size);
      immersionScores.set(dOff, { streak: bestStreak, albumId: bestAlbumId });
    }

    const substantialDays = sortedActiveOffsets.filter((d) => focusScores.has(d) && periodDayIndices.get(d).length >= 3);
    const focusPool = substantialDays.length ? substantialDays : sortedActiveOffsets.filter((d) => focusScores.has(d));
    const focusDay = focusPool.length
      ? focusPool.reduce((best, d) => {
          const a = focusScores.get(d);
          const b = focusScores.get(best);
          if (a.ratio !== b.ratio) return a.ratio > b.ratio ? d : best;
          if (a.count !== b.count) return a.count > b.count ? d : best;
          if (a.total !== b.total) return a.total > b.total ? d : best;
          return d < best ? d : best;
        }, focusPool[0])
      : totalDay;

    const discoveryDay = sortedActiveOffsets.reduce((best, d) =>
      discoveryScores.get(d) > discoveryScores.get(best) ? d : best, sortedActiveOffsets[0]);

    const immersionDay = sortedActiveOffsets.reduce((best, d) =>
      immersionScores.get(d).streak > immersionScores.get(best).streak ? d : best, sortedActiveOffsets[0]);

    const comebackDay = comebackByDay.size
      ? Array.from(comebackByDay.keys()).reduce((best, d) =>
          (comebackByDay.get(d) > comebackByDay.get(best) || (comebackByDay.get(d) === comebackByDay.get(best) && d < best)) ? d : best)
      : totalDay;

    const totalTopTrackId = dayTrackCounts.get(totalDay)
      ? Array.from(dayTrackCounts.get(totalDay).entries()).sort((a, b) => b[1] - a[1])[0][0]
      : null;
    const focusInfo = focusScores.get(focusDay);
    const immersionInfo = immersionScores.get(immersionDay);
    const comebackGap = comebackByDay.get(comebackDay) || 0;

    memorableDays.push(
      {
        kind: "播放最多",
        date: offsetToDate(ctx, totalDay),
        metric: `${periodDayIndices.get(totalDay).length} 次播放`,
        detail: totalTopTrackId !== null ? `當天最常聽《${tracks[totalTopTrackId].name}》` : "這天的播放量最高",
        image: totalTopTrackId !== null ? tracks[totalTopTrackId].image : "",
      },
      {
        kind: "最專一",
        date: offsetToDate(ctx, focusDay),
        metric: focusInfo ? `${focusInfo.count} 次同一首` : "無曲目資料",
        detail: focusInfo ? `${tracks[focusInfo.trackId].name} — ${artists[tracks[focusInfo.trackId].artist_id].name}` : "",
        image: focusInfo ? tracks[focusInfo.trackId].image : "",
      },
      {
        kind: "探索最多",
        date: offsetToDate(ctx, discoveryDay),
        metric: `${discoveryScores.get(discoveryDay)} 位初見歌手`,
        detail: "首次出現僅代表目前保存的紀錄",
        image: "",
      },
      {
        kind: "專輯沉浸",
        date: offsetToDate(ctx, immersionDay),
        metric: immersionInfo.streak > 0 ? `連續 ${immersionInfo.streak} 首` : "無專輯紀錄",
        detail: immersionInfo.albumId >= 0 ? `${albums[immersionInfo.albumId].name} — ${artists[albums[immersionInfo.albumId].artist_id].name}` : "沒有可用專輯資料",
        image: immersionInfo.albumId >= 0 ? albums[immersionInfo.albumId].image : "",
      },
      {
        kind: "久別重逢",
        date: offsetToDate(ctx, comebackDay),
        metric: comebackGap > 0 ? `相隔 ${comebackGap} 天` : "尚無明顯重逢",
        detail: "依資料庫可見的前次播放計算",
        image: "",
      },
    );
  }

  return {
    period,
    overview,
    persona,
    narrative,
    rankings: {
      tracks: rankTracks,
      albums: rankAlbums,
      artists: rankArtists,
      rankedAlbumTotal,
      totalScrobbles: currentTotal,
    },
    artistTimeline,
    artistShift,
    obsessions,
    discoveries: {
      artists: discoveredArtists,
      tracks: discoveredTracks,
    },
    trackLifelines,
    trackRelationships,
    rediscovery: {
      reunions: reunions.slice(0, 8),
      forgotten,
      recentDays,
    },
    dailySeries,
    clock: clockSummary,
    memorableDays,
  };
}

function buildMonthlySeries(ctx, dayCountsMap) {
  if (!ctx.hasData) return [];
  const buckets = new Map();
  for (const [dOff, count] of dayCountsMap.entries()) {
    const iso = offsetToDate(ctx, dOff);
    const ym = iso.slice(0, 7);
    buckets.set(ym, (buckets.get(ym) || 0) + count);
  }
  const months = ctx.chapters.months || [];
  // Return chronological months across observed span
  const ordered = [...months].reverse().map((m) => ({
    label: m.id,
    shortLabel: m.id.slice(2),
    plays: buckets.get(m.id) || 0,
  }));
  return ordered;
}

export function getArtistDossier(ctx, artistId) {
  const artist = ctx.artists[artistId];
  if (!artist) return null;

  const dayCounts = new Map();
  const trackCounts = new Map();
  const albumCounts = new Map();
  const recentEvents = [];
  let totalMs = 0;

  for (let i = 0; i < ctx.events.length; i += 1) {
    const [uts, dOff, hour, minute, , tid] = ctx.events[i];
    if (tid < 0) continue;
    const tr = ctx.tracks[tid];
    if (tr.artist_id !== artistId) continue;

    dayCounts.set(dOff, (dayCounts.get(dOff) || 0) + 1);
    trackCounts.set(tid, (trackCounts.get(tid) || 0) + 1);
    if (tr.album_id >= 0) {
      albumCounts.set(tr.album_id, (albumCounts.get(tr.album_id) || 0) + 1);
    }
    if (tr.duration_ms > 0) totalMs += tr.duration_ms;
    recentEvents.push({ uts, date: offsetToDate(ctx, dOff), hour, minute, trackId: tid });
  }

  recentEvents.reverse();
  const sharePct = ctx.meta.total_scrobbles ? (artist.plays * 100) / ctx.meta.total_scrobbles : 0;

  return {
    type: "artist",
    artist,
    sharePct,
    hours: totalMs / 3_600_000,
    longestStreak: longestStreakFromOffsets(new Set(dayCounts.keys())),
    monthlySeries: buildMonthlySeries(ctx, dayCounts),
    topTracks: Array.from(trackCounts.entries())
      .sort((a, b) => b[1] - a[1] || ctx.tracks[a[0]].key.localeCompare(ctx.tracks[b[0]].key))
      .map(([id, plays]) => ({ id, plays })),
    topAlbums: Array.from(albumCounts.entries())
      .sort((a, b) => b[1] - a[1] || ctx.albums[a[0]].key.localeCompare(ctx.albums[b[0]].key))
      .map(([id, plays]) => ({ id, plays })),
    recentEvents: recentEvents.slice(0, 40),
  };
}

export function getAlbumDossier(ctx, albumId) {
  const album = ctx.albums[albumId];
  if (!album) return null;
  const artist = ctx.artists[album.artist_id];

  const dayCounts = new Map();
  const trackCounts = new Map();
  const recentEvents = [];
  let totalMs = 0;

  for (let i = 0; i < ctx.events.length; i += 1) {
    const [uts, dOff, hour, minute, , tid] = ctx.events[i];
    if (tid < 0) continue;
    const tr = ctx.tracks[tid];
    if (tr.album_id !== albumId) continue;

    dayCounts.set(dOff, (dayCounts.get(dOff) || 0) + 1);
    trackCounts.set(tid, (trackCounts.get(tid) || 0) + 1);
    if (tr.duration_ms > 0) totalMs += tr.duration_ms;
    recentEvents.push({ uts, date: offsetToDate(ctx, dOff), hour, minute, trackId: tid });
  }

  recentEvents.reverse();

  return {
    type: "album",
    album,
    artist,
    hours: totalMs / 3_600_000,
    monthlySeries: buildMonthlySeries(ctx, dayCounts),
    tracks: Array.from(trackCounts.entries())
      .sort((a, b) => b[1] - a[1] || ctx.tracks[a[0]].key.localeCompare(ctx.tracks[b[0]].key))
      .map(([id, plays]) => ({ id, plays })),
    recentEvents: recentEvents.slice(0, 40),
  };
}

export function getTrackDossier(ctx, trackId) {
  const track = ctx.tracks[trackId];
  if (!track) return null;
  const artist = ctx.artists[track.artist_id];
  const album = track.album_id >= 0 ? ctx.albums[track.album_id] : null;

  const dayCounts = new Map();
  const playEvents = [];
  let maxGap = 0;
  let prevDay = null;

  for (let i = 0; i < ctx.events.length; i += 1) {
    const [uts, dOff, hour, minute, , tid] = ctx.events[i];
    if (tid !== trackId) continue;
    dayCounts.set(dOff, (dayCounts.get(dOff) || 0) + 1);
    if (prevDay !== null && dOff - prevDay > maxGap) {
      maxGap = dOff - prevDay;
    }
    prevDay = dOff;
    playEvents.push({ uts, date: offsetToDate(ctx, dOff), hour, minute });
  }

  let peakDay = null;
  let peakCount = 0;
  for (const [dOff, cnt] of dayCounts.entries()) {
    if (cnt > peakCount) {
      peakCount = cnt;
      peakDay = offsetToDate(ctx, dOff);
    }
  }

  playEvents.reverse();

  return {
    type: "track",
    track,
    artist,
    album,
    hours: (track.plays * (track.duration_ms || 0)) / 3_600_000,
    maxGap,
    peakDay,
    peakCount,
    monthlySeries: buildMonthlySeries(ctx, dayCounts),
    playEvents: playEvents.slice(0, 60),
  };
}

export function getDayDossier(ctx, dateStr) {
  if (!ctx.hasData || !dateStr) return null;
  const dOff = ctx.dateToOffset.get(dateStr);
  const indices = dOff !== undefined ? (ctx.eventsByDay.get(dOff) || []) : [];

  const sortedActiveOffsets = Array.from(ctx.eventsByDay.keys()).sort((a, b) => a - b);
  let prevActiveDate = null;
  let nextActiveDate = null;
  if (dOff !== undefined) {
    for (const off of sortedActiveOffsets) {
      if (off < dOff) prevActiveDate = offsetToDate(ctx, off);
      else if (off > dOff && nextActiveDate === null) {
        nextActiveDate = offsetToDate(ctx, off);
        break;
      }
    }
  }

  const artistCounts = new Map();
  const discoveredArtists = new Set();
  const discoveredTracks = new Set();
  const timeline = [];
  let totalMs = 0;
  let covered = 0;

  for (const idx of indices) {
    const [uts, , hour, minute, weekday, tid] = ctx.events[idx];
    const tr = tid >= 0 ? ctx.tracks[tid] : null;
    const ar = tr ? ctx.artists[tr.artist_id] : null;
    const al = tr && tr.album_id >= 0 ? ctx.albums[tr.album_id] : null;

    if (tr) {
      artistCounts.set(tr.artist_id, (artistCounts.get(tr.artist_id) || 0) + 1);
      if (ctx.firstSeenArtist[tr.artist_id] === dOff) discoveredArtists.add(tr.artist_id);
      if (ctx.firstSeenTrack[tid] === dOff) discoveredTracks.add(tid);
      if (tr.duration_ms > 0) {
        totalMs += tr.duration_ms;
        covered += 1;
      }
    }
    timeline.push({ uts, hour, minute, weekday, track: tr, artist: ar, album: al });
  }

  const weekdayIndex = indices.length
    ? ctx.events[indices[0]][4]
    : (parseIsoDate(dateStr).getUTCDay() + 6) % 7;

  return {
    type: "day",
    date: dateStr,
    weekdayLabel: weekdayLabel(weekdayIndex),
    scrobbles: timeline.length,
    uniqueArtists: artistCounts.size,
    hours: totalMs / 3_600_000,
    durationCoveragePct: timeline.length ? (covered * 100) / timeline.length : 0,
    discoveredArtists: Array.from(discoveredArtists),
    discoveredTracks: Array.from(discoveredTracks),
    timeline,
    prevActiveDate,
    nextActiveDate,
  };
}

export function searchCatalog(ctx, rawQuery) {
  const q = String(rawQuery || "").trim().toLowerCase();
  const results = { artists: [], albums: [], tracks: [], days: [] };
  if (!q) {
    results.artists = ctx.artists.slice(0, 4);
    results.tracks = ctx.tracks.slice(0, 5);
    return results;
  }

  results.artists = ctx.artists.filter((a) => a.name.toLowerCase().includes(q)).slice(0, 6);
  results.albums = ctx.albums
    .filter((al) => {
      const arName = ctx.artists[al.artist_id]?.name.toLowerCase() || "";
      return al.name.toLowerCase().includes(q) || arName.includes(q);
    })
    .slice(0, 6);
  results.tracks = ctx.tracks
    .filter((tr) => {
      const arName = ctx.artists[tr.artist_id]?.name.toLowerCase() || "";
      return tr.name.toLowerCase().includes(q) || arName.includes(q);
    })
    .slice(0, 8);

  if (/^\d{4}(-\d{1,2})?(-\d{1,2})?$/.test(q)) {
    const matchedDates = [];
    for (const dOff of ctx.eventsByDay.keys()) {
      const iso = offsetToDate(ctx, dOff);
      if (iso.includes(q)) {
        matchedDates.push({ date: iso, count: ctx.eventsByDay.get(dOff).length });
      }
    }
    results.days = matchedDates.sort((a, b) => b.date.localeCompare(a.date)).slice(0, 6);
  }

  return results;
}
