import "./styles/tokens.css";
import "./styles/app.css";

import { renderCategoryBars, renderTrendChart, type TrendMetric } from "./charts";
import { cleanCsvText } from "./cleaner";
import { serializeCsv, triggerCsvDownload } from "./csv";
import type { AnalyticsSnapshot, CleaningReport, ProductMetric, SegmentName } from "./types";

const moneyFmt = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const intFmt = new Intl.NumberFormat("en-US");

interface AppState {
  snapshot: AnalyticsSnapshot | null;
  liveMode: boolean;
  trendMetric: TrendMetric;
  segment: "all" | SegmentName;
  lastCleanReport: CleaningReport | null;
  uploadedFile: File | null;
  lastTrigger: HTMLElement | null;
}

const state: AppState = {
  snapshot: null,
  liveMode: false,
  trendMetric: "revenue",
  segment: "all",
  lastCleanReport: null,
  uploadedFile: null,
  lastTrigger: null
};

function el<T extends HTMLElement>(id: string): T {
  const node = document.getElementById(id);
  if (!node) throw new Error(`Missing DOM node #${id}`);
  return node as T;
}

function setTheme(theme: "light" | "dark"): void {
  document.documentElement.setAttribute("data-theme", theme);
  const toggle = el<HTMLButtonElement>("themeToggle");
  const isDark = theme === "dark";
  toggle.textContent = isDark ? "Light theme" : "Dark theme";
  toggle.setAttribute("aria-pressed", String(isDark));
  toggle.setAttribute("aria-label", isDark ? "Switch to light theme" : "Switch to dark theme");
  try {
    localStorage.setItem("axion_theme", theme);
  } catch {
    return;
  }
}

function initTheme(): void {
  let saved: string | null = null;
  try {
    saved = localStorage.getItem("axion_theme");
  } catch {
    saved = null;
  }
  setTheme(saved === "dark" ? "dark" : "light");
}

function stockBadgeClass(status: ProductMetric["stock_status"]): string {
  if (status === "critical") return "tag tag-danger";
  if (status === "low") return "tag tag-warn";
  return "tag tag-ok";
}

function segmentBadgeClass(seg: string): string {
  if (seg === "vip") return "tag tag-ok";
  if (seg === "inactive") return "tag tag-warn";
  return "tag tag-neutral";
}

function renderOverview(snap: AnalyticsSnapshot): void {
  el("datasetNotice").textContent = snap.metadata.dataset_notice;
  el("snapshotMeta").textContent = `Engine: ${snap.metadata.database_engine} | Schema v${snap.metadata.schema_version} | Generated: ${snap.metadata.generated_at}`;
  el("runtimeBadge").textContent = state.liveMode ? "Live FastAPI" : "Static snapshot";

  el("kpiRevenue").textContent = moneyFmt.format(snap.kpis.total_revenue);
  el("kpiProfit").textContent = moneyFmt.format(snap.kpis.gross_profit);
  el("kpiMargin").textContent = `${snap.kpis.gross_margin_pct.toFixed(1)}%`;
  el("kpiAov").textContent = moneyFmt.format(snap.kpis.avg_order_value);

  el("kpiOrders").textContent = intFmt.format(snap.kpis.total_orders);
  el("kpiUnits").textContent = intFmt.format(snap.kpis.units_sold);
  el("kpiShoppers").textContent = `${intFmt.format(snap.kpis.active_shoppers)} / ${intFmt.format(snap.kpis.total_customers)}`;
  el("kpiViews").textContent = intFmt.format(snap.kpis.total_views);
  el("kpiViewToCart").textContent = `${snap.kpis.view_to_cart_rate.toFixed(1)}%`;
  el("kpiLowStock").textContent = `${snap.kpis.low_stock_products} (${snap.kpis.critical_stock_products} crit.)`;
}

function renderTrends(snap: AnalyticsSnapshot): void {
  renderTrendChart(el("trendChart"), snap.daily_trend, state.trendMetric, el("chartReadout"));
  renderCategoryBars(el("categoryBars"), snap.categories);
  el("abandonedSummary").textContent = `${snap.kpis.abandoned_carts} abandoned (${moneyFmt.format(snap.kpis.abandoned_value)})`;

  const funnel = el("funnelSummary");
  const steps = [
    ["Views", intFmt.format(snap.kpis.total_views)],
    ["Cart adds", `${intFmt.format(snap.kpis.total_cart_adds)} (${snap.kpis.view_to_cart_rate.toFixed(1)}%)`],
    ["Units sold", `${intFmt.format(snap.kpis.units_sold)} (${snap.kpis.cart_to_order_rate.toFixed(1)}%)`]
  ];
  funnel.replaceChildren(
    ...steps.map(([label, value]) => {
      const box = document.createElement("div");
      const p1 = document.createElement("p");
      p1.className = "funnel-step-label";
      p1.textContent = label;
      const p2 = document.createElement("p");
      p2.className = "funnel-step-val";
      p2.textContent = value;
      box.append(p1, p2);
      return box;
    })
  );
}

function populateCategoryOptions(snap: AnalyticsSnapshot): void {
  const select = el<HTMLSelectElement>("categoryFilter");
  const current = select.value || "all";
  const allOpt = document.createElement("option");
  allOpt.value = "all";
  allOpt.textContent = "All categories";
  const opts = snap.categories.map((cat) => {
    const opt = document.createElement("option");
    opt.value = cat.slug;
    opt.textContent = cat.name;
    return opt;
  });
  select.replaceChildren(allOpt, ...opts);
  select.value = current;
}

function openProductDialog(product: ProductMetric, trigger: HTMLElement): void {
  state.lastTrigger = trigger;
  el("dialogSku").textContent = `${product.sku} | ${product.category}`;
  el("dialogTitle").textContent = product.name;

  const body = el("dialogBody");
  const hero = document.createElement("div");
  hero.className = "dialog-hero";

  const img = document.createElement("img");
  img.src = `/${product.image_path}`;
  img.alt = product.name;
  img.width = 120;
  img.height = 120;
  img.className = "dialog-image";

  const heroMeta = document.createElement("div");
  const sub = document.createElement("p");
  sub.className = "state-copy";
  sub.textContent = `Subcategory: ${product.subcategory}. Margin per unit: ${moneyFmt.format(product.unit_price - product.unit_cost)}.`;
  const tag = document.createElement("span");
  tag.className = stockBadgeClass(product.stock_status);
  tag.textContent = `Stock ${product.stock_status}: ${product.stock_qty} units (reorder ${product.reorder_point})`;
  heroMeta.append(sub, tag);
  hero.append(img, heroMeta);

  const metrics = document.createElement("dl");
  metrics.className = "dialog-metrics";
  const entries = [
    ["Unit price", moneyFmt.format(product.unit_price)],
    ["Unit cost", moneyFmt.format(product.unit_cost)],
    ["Revenue", moneyFmt.format(product.revenue)],
    ["Gross profit", moneyFmt.format(product.gross_profit)],
    ["Views / Cart", `${product.views} / ${product.cart_adds}`],
    ["Days of cover", product.days_of_cover >= 999 ? "No velocity" : `${product.days_of_cover.toFixed(1)} d`]
  ];
  metrics.append(
    ...entries.map(([k, v]) => {
      const box = document.createElement("div");
      const dt = document.createElement("dt");
      dt.textContent = k;
      const dd = document.createElement("dd");
      dd.textContent = v;
      box.append(dt, dd);
      return box;
    })
  );

  body.replaceChildren(hero, metrics);
  const dialog = el<HTMLDialogElement>("productDialog");
  dialog.showModal();
}

function renderCatalog(snap: AnalyticsSnapshot): void {
  const q = el<HTMLInputElement>("searchInput").value.trim().toLowerCase();
  const cat = el<HTMLSelectElement>("categoryFilter").value;
  const stock = el<HTMLSelectElement>("stockFilter").value;
  const sort = el<HTMLSelectElement>("sortSelect").value;

  let items = snap.products.filter((p) => {
    if (q && !p.name.toLowerCase().includes(q) && !p.sku.toLowerCase().includes(q) && !p.subcategory.toLowerCase().includes(q)) {
      return false;
    }
    if (cat !== "all" && p.category_slug !== cat) return false;
    if (stock !== "all" && p.stock_status !== stock) return false;
    return true;
  });

  const sorters: Record<string, (a: ProductMetric, b: ProductMetric) => number> = {
    revenue_desc: (a, b) => b.revenue - a.revenue,
    views_desc: (a, b) => b.views - a.views,
    conversion_desc: (a, b) => b.conversion_pct - a.conversion_pct,
    stock_asc: (a, b) => a.stock_qty - b.stock_qty,
    price_desc: (a, b) => b.unit_price - a.unit_price,
    price_asc: (a, b) => a.unit_price - b.unit_price,
    name_asc: (a, b) => a.name.localeCompare(b.name)
  };
  items = [...items].sort(sorters[sort] ?? sorters.revenue_desc);

  el("catalogCount").textContent = `Showing ${items.length} of ${snap.products.length} SKUs`;
  const empty = el("catalogEmpty");
  const wrap = el("catalogTableWrap");
  if (items.length === 0) {
    empty.hidden = false;
    wrap.hidden = true;
    return;
  }
  empty.hidden = true;
  wrap.hidden = false;

  const body = el("catalogBody");
  body.replaceChildren(
    ...items.map((p) => {
      const tr = document.createElement("tr");

      const prodTd = document.createElement("td");
      const wrapDiv = document.createElement("div");
      wrapDiv.className = "product-cell";
      const img = document.createElement("img");
      img.src = `/${p.image_path}`;
      img.alt = p.name;
      img.width = 48;
      img.height = 48;
      img.loading = "lazy";
      img.className = "product-thumb";
      const txtDiv = document.createElement("div");
      const nameP = document.createElement("p");
      nameP.className = "product-name";
      nameP.textContent = p.name;
      const skuP = document.createElement("p");
      skuP.className = "product-sku";
      skuP.textContent = p.sku;
      txtDiv.append(nameP, skuP);
      wrapDiv.append(img, txtDiv);
      prodTd.appendChild(wrapDiv);

      const catTd = document.createElement("td");
      catTd.textContent = p.category;

      const priceTd = document.createElement("td");
      priceTd.className = "num";
      priceTd.textContent = moneyFmt.format(p.unit_price);

      const stockTd = document.createElement("td");
      stockTd.className = "num";
      const stockTag = document.createElement("span");
      stockTag.className = stockBadgeClass(p.stock_status);
      stockTag.textContent = `${p.stock_qty} ${p.stock_status}`;
      stockTd.appendChild(stockTag);

      const viewsTd = document.createElement("td");
      viewsTd.className = "num";
      viewsTd.textContent = intFmt.format(p.views);

      const unitsTd = document.createElement("td");
      unitsTd.className = "num";
      unitsTd.textContent = intFmt.format(p.units_sold);

      const convTd = document.createElement("td");
      convTd.className = "num";
      convTd.textContent = `${p.conversion_pct.toFixed(1)}%`;

      const revTd = document.createElement("td");
      revTd.className = "num";
      revTd.textContent = moneyFmt.format(p.revenue);

      const actionTd = document.createElement("td");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-secondary btn-compact";
      btn.textContent = "Details";
      btn.setAttribute("aria-label", `Inspect ${p.name}`);
      btn.addEventListener("click", () => openProductDialog(p, btn));
      actionTd.appendChild(btn);

      tr.append(prodTd, catTd, priceTd, stockTd, viewsTd, unitsTd, convTd, revTd, actionTd);
      return tr;
    })
  );
}

function renderCustomers(snap: AnalyticsSnapshot): void {
  const strip = el("segmentStrip");
  strip.replaceChildren(
    ...snap.segments.map((seg) => {
      const card = document.createElement("div");
      card.className = "segment-card";
      const name = document.createElement("p");
      name.className = "segment-name";
      name.textContent = `${seg.segment.toUpperCase()} (${seg.share_pct.toFixed(1)}%)`;
      const count = document.createElement("p");
      count.className = "segment-count";
      count.textContent = `${seg.customers} accounts`;
      const rev = document.createElement("p");
      rev.className = "segment-rev";
      rev.textContent = moneyFmt.format(seg.revenue);
      card.append(name, count, rev);
      return card;
    })
  );

  const items = state.segment === "all" ? snap.customers : snap.customers.filter((c) => c.segment === state.segment);
  const empty = el("customersEmpty");
  const wrap = el("customersTableWrap");
  if (items.length === 0) {
    empty.hidden = false;
    wrap.hidden = true;
    return;
  }
  empty.hidden = true;
  wrap.hidden = false;

  el("customersBody").replaceChildren(
    ...items.map((c) => {
      const tr = document.createElement("tr");
      const nameTd = document.createElement("td");
      const pName = document.createElement("p");
      pName.className = "product-name";
      pName.textContent = c.full_name;
      const pEmail = document.createElement("p");
      pEmail.className = "product-sku";
      pEmail.textContent = c.email;
      nameTd.append(pName, pEmail);

      const countryTd = document.createElement("td");
      countryTd.textContent = c.country_code;

      const segTd = document.createElement("td");
      const tag = document.createElement("span");
      tag.className = segmentBadgeClass(c.segment);
      tag.textContent = c.segment.toUpperCase();
      segTd.appendChild(tag);

      const ordTd = document.createElement("td");
      ordTd.className = "num";
      ordTd.textContent = intFmt.format(c.orders_count);

      const viewTd = document.createElement("td");
      viewTd.className = "num";
      viewTd.textContent = intFmt.format(c.views_count);

      const aovTd = document.createElement("td");
      aovTd.className = "num";
      aovTd.textContent = moneyFmt.format(c.avg_order_value);

      const spendTd = document.createElement("td");
      spendTd.className = "num";
      spendTd.textContent = moneyFmt.format(c.total_spend);

      const recTd = document.createElement("td");
      recTd.className = "num";
      recTd.textContent = c.orders_count > 0 ? `${c.recency_days} d` : "None";

      tr.append(nameTd, countryTd, segTd, ordTd, viewTd, aovTd, spendTd, recTd);
      return tr;
    })
  );
}

function renderAudit(snap: AnalyticsSnapshot): void {
  el("auditBody").replaceChildren(
    ...snap.ingestion_runs.map((run) => {
      const tr = document.createElement("tr");
      const vals = [
        String(run.id),
        run.filename,
        run.file_sha256,
        String(run.rows_read),
        String(run.rows_accepted),
        String(run.rows_deduplicated),
        String(run.rows_rejected),
        run.status,
        run.created_at
      ];
      vals.forEach((v, idx) => {
        const td = document.createElement("td");
        if (idx >= 3 && idx <= 6) td.className = "num";
        if (idx === 2 || idx === 8) {
          const span = document.createElement("span");
          span.className = "mono-meta";
          span.textContent = v;
          td.appendChild(span);
        } else if (idx === 7) {
          const tag = document.createElement("span");
          tag.className = run.status === "completed" ? "tag tag-ok" : run.status === "failed" ? "tag tag-danger" : "tag tag-warn";
          tag.textContent = v;
          td.appendChild(tag);
        } else {
          td.textContent = v;
        }
        tr.appendChild(td);
      });
      return tr;
    })
  );
}

function renderCleanReport(report: CleaningReport): void {
  state.lastCleanReport = report;
  el("cleanEmpty").hidden = true;
  el("cleanResults").hidden = false;

  el("statRead").textContent = String(report.rows_read);
  el("statAccepted").textContent = String(report.rows_accepted);
  el("statDedup").textContent = String(report.rows_deduplicated);
  el("statRejected").textContent = String(report.rows_rejected);

  el<HTMLButtonElement>("downloadCleanedBtn").disabled = report.valid_rows.length === 0;
  el<HTMLButtonElement>("downloadQuarantineBtn").disabled = report.rejected_rows.length === 0;

  const qBody = el("quarantineBody");
  if (report.rejected_rows.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 3;
    td.textContent = "Zero quarantined rows.";
    tr.appendChild(td);
    qBody.replaceChildren(tr);
  } else {
    qBody.replaceChildren(
      ...report.rejected_rows.map((item) => {
        const tr = document.createElement("tr");
        const rTd = document.createElement("td");
        rTd.className = "num";
        rTd.textContent = String(item.row_number);
        const fTd = document.createElement("td");
        const fTag = document.createElement("span");
        fTag.className = "tag tag-danger";
        fTag.textContent = item.field;
        fTd.appendChild(fTag);
        const mTd = document.createElement("td");
        mTd.textContent = item.reason;
        tr.append(rTd, fTd, mTd);
        return tr;
      })
    );
  }

  const cBody = el("cleanedBody");
  if (report.valid_rows.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 7;
    td.textContent = "No valid rows accepted.";
    tr.appendChild(td);
    cBody.replaceChildren(tr);
  } else {
    cBody.replaceChildren(
      ...report.valid_rows.map((row) => {
        const tr = document.createElement("tr");
        const cells = [row.order_code, row.order_date, row.customer_email, row.sku, String(row.quantity), moneyFmt.format(row.line_total), row.status];
        cells.forEach((value, idx) => {
          const td = document.createElement("td");
          if (idx === 4 || idx === 5) td.className = "num";
          if (idx === 0 || idx === 3) {
            const span = document.createElement("span");
            span.className = "mono-meta";
            span.textContent = value;
            td.appendChild(span);
          } else {
            td.textContent = value;
          }
          tr.appendChild(td);
        });
        return tr;
      })
    );
  }
}

async function runCleaningPipeline(): Promise<void> {
  const snap = state.snapshot;
  if (!snap) return;
  const feedback = el("pipelineFeedback");
  const textarea = el<HTMLTextAreaElement>("csvPreviewText");

  if (state.liveMode && state.uploadedFile && state.uploadedFile.name.toLowerCase().endsWith(".xlsx")) {
    feedback.textContent = "Uploading XLSX file to FastAPI dry-run validator...";
    const form = new FormData();
    form.append("file", state.uploadedFile);
    try {
      const resp = await fetch("/api/v1/ingest?dry_run=true", { method: "POST", body: form });
      if (!resp.ok) {
        const errBody = await resp.json().catch(() => ({ detail: resp.statusText }));
        feedback.textContent = `Validation failed: ${errBody.detail ?? resp.statusText}`;
        return;
      }
      const report = (await resp.json()) as CleaningReport;
      renderCleanReport(report);
      feedback.textContent = `Validated ${report.filename} via FastAPI dry-run (${report.rows_accepted} accepted, ${report.rows_deduplicated} deduplicated, ${report.rows_rejected} quarantined).`;
      return;
    } catch (err) {
      feedback.textContent = `Request failed: ${err instanceof Error ? err.message : "network error"}`;
      return;
    }
  }

  const rawText = textarea.value.trim();
  if (!rawText) {
    feedback.textContent = "Load the messy sample CSV, upload a file, or paste CSV rows first.";
    return;
  }

  const fileName = state.uploadedFile ? state.uploadedFile.name : "messy_orders_sample.csv";

  if (state.liveMode) {
    const form = new FormData();
    form.append("file", new Blob([rawText], { type: "text/csv" }), fileName);
    try {
      const resp = await fetch("/api/v1/ingest?dry_run=true", { method: "POST", body: form });
      if (resp.ok) {
        const report = (await resp.json()) as CleaningReport;
        renderCleanReport(report);
        feedback.textContent = `Validated ${report.filename} via FastAPI dry-run (${report.rows_accepted} accepted, ${report.rows_deduplicated} deduplicated, ${report.rows_rejected} quarantined).`;
        return;
      }
    } catch {
      feedback.textContent = "Live endpoint unreachable, falling back to browser validator.";
    }
  }

  const validSkus = new Set(snap.products.map((p) => p.sku.toUpperCase()));
  const report = cleanCsvText(rawText, validSkus, fileName);
  renderCleanReport(report);
  feedback.textContent = `Validated ${report.filename} in browser (${report.rows_accepted} accepted, ${report.rows_deduplicated} deduplicated, ${report.rows_rejected} quarantined).`;
}

// Probe live FastAPI backend first; degrade cleanly to static snapshot on Cloudflare Workers.
async function loadData(): Promise<void> {
  el("loadingState").hidden = false;
  el("errorState").hidden = true;
  el("appContent").hidden = true;

  let loaded: AnalyticsSnapshot | null = null;
  let live = false;

  try {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 2200);
    const resp = await fetch("/api/v1/snapshot", { signal: ctrl.signal });
    clearTimeout(timer);
    if (resp.ok) {
      loaded = (await resp.json()) as AnalyticsSnapshot;
      live = true;
    }
  } catch {
    live = false;
  }

  if (!loaded) {
    try {
      const fallback = await fetch("/data/analytics_snapshot.json");
      if (!fallback.ok) {
        throw new Error(`Static snapshot returned HTTP ${fallback.status}`);
      }
      loaded = (await fallback.json()) as AnalyticsSnapshot;
    } catch (err) {
      el("loadingState").hidden = true;
      el("errorState").hidden = false;
      el("errorMessage").textContent = err instanceof Error ? err.message : "Failed to load analytics snapshot.";
      return;
    }
  }

  state.snapshot = loaded;
  state.liveMode = live;

  populateCategoryOptions(loaded);
  renderOverview(loaded);
  renderTrends(loaded);
  renderCatalog(loaded);
  renderCustomers(loaded);
  renderAudit(loaded);

  el("loadingState").hidden = true;
  el("appContent").hidden = false;
}

function bindEvents(): void {
  el("themeToggle").addEventListener("click", () => {
    const cur = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
    setTheme(cur === "dark" ? "light" : "dark");
  });

  el("retryBtn").addEventListener("click", () => {
    void loadData();
  });

  el("exportProductsBtn").addEventListener("click", () => {
    if (!state.snapshot) return;
    const rows = state.snapshot.products as unknown as Record<string, unknown>[];
    triggerCsvDownload("axion_products.csv", serializeCsv(Object.keys(rows[0] ?? {}), rows));
  });

  el("exportCustomersBtn").addEventListener("click", () => {
    if (!state.snapshot) return;
    const rows = state.snapshot.customers as unknown as Record<string, unknown>[];
    triggerCsvDownload("axion_customers_rfm.csv", serializeCsv(Object.keys(rows[0] ?? {}), rows));
  });

  document.querySelectorAll<HTMLButtonElement>("[data-metric]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const metric = btn.dataset.metric as TrendMetric;
      state.trendMetric = metric;
      document.querySelectorAll<HTMLButtonElement>("[data-metric]").forEach((other) => {
        const active = other === btn;
        other.classList.toggle("is-active", active);
        other.setAttribute("aria-pressed", String(active));
      });
      if (state.snapshot) {
        renderTrendChart(el("trendChart"), state.snapshot.daily_trend, metric, el("chartReadout"));
      }
    });
  });

  const refreshCatalog = () => {
    if (state.snapshot) renderCatalog(state.snapshot);
  };
  el("searchInput").addEventListener("input", refreshCatalog);
  el("categoryFilter").addEventListener("change", refreshCatalog);
  el("stockFilter").addEventListener("change", refreshCatalog);
  el("sortSelect").addEventListener("change", refreshCatalog);
  el("catalogFilters").addEventListener("submit", (e) => {
    e.preventDefault();
    refreshCatalog();
  });

  const resetFilters = () => {
    el<HTMLInputElement>("searchInput").value = "";
    el<HTMLSelectElement>("categoryFilter").value = "all";
    el<HTMLSelectElement>("stockFilter").value = "all";
    el<HTMLSelectElement>("sortSelect").value = "revenue_desc";
    refreshCatalog();
  };
  el("resetFiltersBtn").addEventListener("click", resetFilters);
  el("emptyResetBtn").addEventListener("click", resetFilters);

  document.querySelectorAll<HTMLButtonElement>("[data-segment]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.segment = (btn.dataset.segment ?? "all") as "all" | SegmentName;
      document.querySelectorAll<HTMLButtonElement>("[data-segment]").forEach((other) => {
        const active = other === btn;
        other.classList.toggle("is-active", active);
        other.setAttribute("aria-pressed", String(active));
      });
      if (state.snapshot) renderCustomers(state.snapshot);
    });
  });

  const dialog = el<HTMLDialogElement>("productDialog");
  el("closeDialogBtn").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", (e) => {
    if (e.target === dialog) dialog.close();
  });
  // Restore focus to the row button that opened the product detail dialog.
  dialog.addEventListener("close", () => {
    if (state.lastTrigger) {
      state.lastTrigger.focus();
      state.lastTrigger = null;
    }
  });

  el("loadSampleBtn").addEventListener("click", () => {
    if (!state.snapshot) return;
    state.uploadedFile = null;
    el<HTMLInputElement>("csvFileInput").value = "";
    el<HTMLTextAreaElement>("csvPreviewText").value = state.snapshot.sample_messy_csv;
    el("pipelineFeedback").textContent = "Loaded built-in messy sample CSV (12 rows including duplicates and invalid records).";
  });

  el<HTMLInputElement>("csvFileInput").addEventListener("change", async (e) => {
    const input = e.target as HTMLInputElement;
    const file = input.files?.[0] ?? null;
    state.uploadedFile = file;
    if (!file) return;
    if (file.name.toLowerCase().endsWith(".xlsx")) {
      el<HTMLTextAreaElement>("csvPreviewText").value = "";
      el("pipelineFeedback").textContent = state.liveMode
        ? `Selected ${file.name}. Click Run cleaning pipeline to validate via FastAPI OpenPyXL parser.`
        : `Selected ${file.name}. XLSX parsing requires Live FastAPI mode; export as CSV for browser-only validation.`;
      return;
    }
    const text = await file.text();
    el<HTMLTextAreaElement>("csvPreviewText").value = text;
    el("pipelineFeedback").textContent = `Loaded ${file.name} (${file.size} bytes).`;
  });

  el("runCleanBtn").addEventListener("click", () => {
    void runCleaningPipeline();
  });

  el("downloadCleanedBtn").addEventListener("click", () => {
    if (!state.lastCleanReport || state.lastCleanReport.valid_rows.length === 0) return;
    const rows = state.lastCleanReport.valid_rows as unknown as Record<string, unknown>[];
    triggerCsvDownload("axion_cleaned_orders.csv", serializeCsv(Object.keys(rows[0]), rows));
  });

  el("downloadQuarantineBtn").addEventListener("click", () => {
    if (!state.lastCleanReport || state.lastCleanReport.rejected_rows.length === 0) return;
    const rows = state.lastCleanReport.rejected_rows.map((r) => ({
      row_number: r.row_number,
      field: r.field,
      reason: r.reason,
      raw_json: JSON.stringify(r.raw_values)
    }));
    triggerCsvDownload("axion_quarantined_rows.csv", serializeCsv(["row_number", "field", "reason", "raw_json"], rows));
  });
}

initTheme();
bindEvents();
void loadData();
