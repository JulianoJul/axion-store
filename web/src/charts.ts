import type { CategoryMetric, DailyTrendPoint } from "./types";

export type TrendMetric = "revenue" | "orders" | "views";

function formatMetric(metric: TrendMetric, value: number): string {
  if (metric === "revenue") {
    return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(value);
  }
  return new Intl.NumberFormat("en-US").format(value);
}

export interface ChartLabels {
  peak: string;
  orders: string;
  views: string;
}

const DEFAULT_CHART_LABELS: ChartLabels = {
  peak: "Peak",
  orders: "orders",
  views: "views"
};

// Inline SVG bars avoid third-party chart bundles and support keyboard focus per day.
export function renderTrendChart(
  container: HTMLElement,
  series: DailyTrendPoint[],
  metric: TrendMetric,
  readoutEl: HTMLElement,
  labels: ChartLabels = DEFAULT_CHART_LABELS
): void {
  const width = 680;
  const height = 240;
  const padLeft = 56;
  const padRight = 32;
  const padTop = 18;
  const padBottom = 34;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const maxVal = Math.max(1, ...series.map((d) => d[metric]));
  const step = plotW / Math.max(1, series.length);
  const barW = Math.max(6, step - 4);

  const svgNs = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNs, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("class", "trend-svg");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `30-day daily ${metric} bar chart`);

  const ticks = [0, 0.5, 1];
  for (const frac of ticks) {
    const y = padTop + plotH - frac * plotH;
    const line = document.createElementNS(svgNs, "line");
    line.setAttribute("x1", String(padLeft));
    line.setAttribute("x2", String(width - padRight));
    line.setAttribute("y1", String(y));
    line.setAttribute("y2", String(y));
    line.setAttribute("class", "chart-axis-line");
    svg.appendChild(line);

    const label = document.createElementNS(svgNs, "text");
    label.setAttribute("x", String(padLeft - 8));
    label.setAttribute("y", String(y + 4));
    label.setAttribute("text-anchor", "end");
    label.setAttribute("class", "chart-axis-label");
    label.textContent = metric === "revenue" ? `$${Math.round(maxVal * frac)}` : String(Math.round(maxVal * frac));
    svg.appendChild(label);
  }

  series.forEach((point, idx) => {
    const val = point[metric];
    const barH = Math.max(val > 0 ? 3 : 1, (val / maxVal) * plotH);
    const x = padLeft + idx * step + (step - barW) / 2;
    const y = padTop + plotH - barH;

    const rect = document.createElementNS(svgNs, "rect");
    rect.setAttribute("x", x.toFixed(1));
    rect.setAttribute("y", y.toFixed(1));
    rect.setAttribute("width", barW.toFixed(1));
    rect.setAttribute("height", barH.toFixed(1));
    rect.setAttribute("rx", "2");
    rect.setAttribute("class", "chart-bar");
    rect.setAttribute("tabindex", "0");
    rect.setAttribute("role", "button");
    const summaryText = `${point.date}: ${formatMetric(metric, val)} (${point.orders} ${labels.orders}, ${point.views} ${labels.views})`;
    rect.setAttribute("aria-label", summaryText);

    const show = () => {
      readoutEl.textContent = summaryText;
    };
    rect.addEventListener("mouseenter", show);
    rect.addEventListener("focus", show);
    rect.addEventListener("click", show);
    rect.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        show();
      }
    });

    svg.appendChild(rect);

    if (idx === 0 || idx === Math.floor(series.length / 2) || idx === series.length - 1) {
      const dateLabel = document.createElementNS(svgNs, "text");
      dateLabel.setAttribute("x", (x + barW / 2).toFixed(1));
      dateLabel.setAttribute("y", String(height - 10));
      dateLabel.setAttribute("text-anchor", idx === 0 ? "start" : idx === series.length - 1 ? "end" : "middle");
      dateLabel.setAttribute("class", "chart-axis-label");
      dateLabel.textContent = point.date.slice(5);
      svg.appendChild(dateLabel);
    }
  });

  container.replaceChildren(svg);
  const first = series[0];
  if (first) {
    const peak = series.reduce((best, cur) => (cur[metric] > best[metric] ? cur : best), first);
    readoutEl.textContent = `${labels.peak} ${peak.date}: ${formatMetric(metric, peak[metric])}`;
  }
}

export function renderCategoryBars(container: HTMLElement, categories: CategoryMetric[]): void {
  const maxRev = Math.max(1, ...categories.map((c) => c.revenue));
  const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
  const fragment = document.createDocumentFragment();

  for (const cat of categories) {
    const row = document.createElement("div");
    row.className = "bar-row";

    const meta = document.createElement("div");
    meta.className = "bar-meta";

    const name = document.createElement("span");
    name.className = "bar-name";
    name.textContent = cat.name;

    const val = document.createElement("span");
    val.className = "bar-value";
    val.textContent = `${money.format(cat.revenue)} (${cat.revenue_share_pct.toFixed(1)}%)`;

    meta.append(name, val);

    const track = document.createElement("div");
    track.className = "bar-track";
    const fill = document.createElement("div");
    fill.className = "bar-fill";
    fill.style.width = `${Math.max(2, (cat.revenue / maxRev) * 100).toFixed(1)}%`;
    track.appendChild(fill);

    row.append(meta, track);
    fragment.appendChild(row);
  }

  container.replaceChildren(fragment);
}
