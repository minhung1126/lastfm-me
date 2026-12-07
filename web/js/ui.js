const ESC_MAP = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

const FALLBACK_PALETTES = [
  ["#3B1F1B", "#8E3427"],
  ["#2F261A", "#7A5B2C"],
  ["#192D27", "#2F6B5A"],
  ["#1E2738", "#3F5882"],
  ["#31202C", "#784266"],
  ["#2B231D", "#6E4A31"],
];

let fallbackListenerAttached = false;
let tooltipElement = null;

export function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ESC_MAP[ch]);
}

export function safeUrl(value) {
  const text = String(value ?? "").trim();
  const lower = text.toLowerCase();
  if (lower.startsWith("https://") || lower.startsWith("http://")) {
    return text;
  }
  return "";
}

export function formatNumber(value) {
  return Number(value || 0).toLocaleString("en-US");
}

export function formatHours(hours) {
  if (!Number.isFinite(hours) || hours <= 0) {
    return "0.0";
  }
  return hours >= 100 ? Math.round(hours).toLocaleString("en-US") : hours.toFixed(1);
}

export function formatTrackDuration(ms) {
  const totalSec = Math.round(Number(ms || 0) / 1000);
  if (totalSec <= 0) return "未知曲長";
  const mins = Math.floor(totalSec / 60);
  const secs = totalSec % 60;
  return `${mins}:${String(secs).padStart(2, "0")}`;
}

export function formatTime(hour, minute) {
  return `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`;
}

export function formatRange(startDate, endDate) {
  if (!startDate) return "尚無資料";
  if (!endDate || startDate === endDate) return startDate;
  return `${startDate} 至 ${endDate}`;
}

export function hashIndex(text, modulo) {
  let hash = 2166136261;
  const str = String(text || "");
  for (let i = 0; i < str.length; i += 1) {
    hash ^= str.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return (hash >>> 0) % modulo;
}

export function monogramFor(label) {
  const trimmed = String(label || "").trim();
  if (!trimmed) return "♪";
  const firstChar = Array.from(trimmed)[0];
  return firstChar ? firstChar.toUpperCase() : "♪";
}

export function ensureImageFallbackHandler() {
  if (fallbackListenerAttached) return;
  fallbackListenerAttached = true;
  document.addEventListener(
    "error",
    (event) => {
      const target = event.target;
      if (target instanceof HTMLImageElement && target.dataset.vinylImg === "1") {
        target.parentElement?.classList.add("is-missing");
      }
    },
    true,
  );
}

export function renderArtwork(image, label, seedKey, sizeClass = "artwork-sm", extraClass = "") {
  const safeImg = safeUrl(image);
  const palette = FALLBACK_PALETTES[hashIndex(seedKey || label, FALLBACK_PALETTES.length)];
  const monogram = monogramFor(label);
  const missingClass = safeImg ? "" : "is-missing";
  const classes = ["artwork-box", sizeClass, missingClass, extraClass].filter(Boolean).join(" ");
  const imgTag = safeImg
    ? `<img src="${esc(safeImg)}" alt="${esc(label || "專輯封面")}" loading="lazy" decoding="async" data-vinyl-img="1">`
    : "";

  return `
    <span class="${classes}" aria-hidden="true">
      ${imgTag}
      <span class="vinyl-fallback" style="background-color:${palette[0]};background-image:radial-gradient(circle at center, rgba(17,16,14,0.92) 0 10%, ${palette[1]} 11% 34%, transparent 35%), repeating-radial-gradient(circle at center, rgba(255,255,255,0.06) 0 1px, transparent 1px 4px);">
        <span>${esc(monogram)}</span>
      </span>
    </span>
  `;
}

export function renderVinylShowcase(image, label, seedKey) {
  const safeImg = safeUrl(image);
  const palette = FALLBACK_PALETTES[hashIndex(seedKey || label, FALLBACK_PALETTES.length)];
  const monogram = monogramFor(label);
  const missingClass = safeImg ? "" : "is-missing";
  const imgTag = safeImg
    ? `<img src="${esc(safeImg)}" alt="${esc(label || "封面視覺")}" loading="lazy" decoding="async" data-vinyl-img="1">`
    : "";

  return `
    <div class="vinyl-showcase" aria-hidden="true">
      <div class="vinyl-disc"></div>
      <div class="vinyl-sleeve artwork-box ${missingClass}">
        ${imgTag}
        <span class="vinyl-fallback" style="font-size:2.4rem;background-color:${palette[0]};background-image:radial-gradient(circle at center, rgba(17,16,14,0.92) 0 10%, ${palette[1]} 11% 34%, transparent 35%), repeating-radial-gradient(circle at center, rgba(255,255,255,0.06) 0 1px, transparent 1px 5px);">
          <span>${esc(monogram)}</span>
        </span>
      </div>
    </div>
  `;
}

export function initThemeToggle(button, iconEl) {
  const storageKey = "lastfm-me-theme";
  const apply = (theme) => {
    const valid = theme === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", valid);
    if (iconEl) {
      iconEl.textContent = valid === "dark" ? "☀" : "☾";
    }
    button?.setAttribute(
      "title",
      valid === "dark" ? "切換為淺色紙本主題" : "切換為深色黑膠主題",
    );
  };

  let saved = "dark";
  try {
    saved = localStorage.getItem(storageKey) || "dark";
  } catch {
    saved = "dark";
  }
  apply(saved);

  button?.addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme") || "dark";
    const next = current === "dark" ? "light" : "dark";
    apply(next);
    try {
      localStorage.setItem(storageKey, next);
    } catch {
      // Ignore storage errors in private mode.
    }
  });
}

export function initTooltip() {
  tooltipElement = document.getElementById("chart-tooltip");
}

export function showTooltip(event, htmlContent) {
  if (!tooltipElement) return;
  tooltipElement.innerHTML = htmlContent;
  tooltipElement.hidden = false;
  const pad = 14;
  const rect = tooltipElement.getBoundingClientRect();
  const clientX = event.clientX ?? (event.touches?.[0]?.clientX || 0);
  const clientY = event.clientY ?? (event.touches?.[0]?.clientY || 0);
  let left = clientX + pad;
  let top = clientY + pad;
  if (left + rect.width > window.innerWidth - 10) {
    left = Math.max(10, clientX - rect.width - pad);
  }
  if (top + rect.height > window.innerHeight - 10) {
    top = Math.max(10, clientY - rect.height - pad);
  }
  tooltipElement.style.left = `${left}px`;
  tooltipElement.style.top = `${top}px`;
}

export function hideTooltip() {
  if (!tooltipElement) return;
  tooltipElement.hidden = true;
}
