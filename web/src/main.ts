import "./styles/tokens.css";
import "./styles/app.css";

import { renderCategoryBars, renderTrendChart, type TrendMetric } from "./charts";
import { cleanCsvText } from "./cleaner";
import { serializeCsv, triggerCsvDownload } from "./csv";
import { t, type Locale, type TranslationKey } from "./i18n";
import type { AnalyticsSnapshot, CleaningReport, ProductMetric, SegmentName } from "./types";

const moneyFmt = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const intFmt = new Intl.NumberFormat("en-US");

type ViewState =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; snapshot: AnalyticsSnapshot; liveMode: boolean };

interface AppState {
  view: ViewState;
  locale: Locale;
  trendMetric: TrendMetric;
  segment: "all" | SegmentName;
  lastCleanReport: CleaningReport | null;
  uploadedFile: File | null;
  lastTrigger: HTMLElement | null;
}

const state: AppState = {
  view: { kind: "loading" },
  locale: "en",
  trendMetric: "revenue",
  segment: "all",
  lastCleanReport: null,
  uploadedFile: null,
  lastTrigger: null
};

function currentSnapshot(): AnalyticsSnapshot | null {
  return state.view.kind === "ready" ? state.view.snapshot : null;
}

function isLiveMode(): boolean {
  return state.view.kind === "ready" && state.view.liveMode;
}

// Single state transition entry point keeps loading, error, and ready DOM containers mutually exclusive.
function applyViewState(view: ViewState): void {
  state.view = view;
  if (view.kind === "loading") {
    el("loadingState").hidden = false;
    el("errorState").hidden = true;
    el("appContent").hidden = true;
    el("runtimeBadge").textContent = tr("runtimeLoading");
    return;
  }
  if (view.kind === "error") {
    el("loadingState").hidden = true;
    el("errorState").hidden = false;
    el("appContent").hidden = true;
    el("errorMessage").textContent = view.message;
    el("runtimeBadge").textContent = tr("errorTitle");
    return;
  }
  renderSnapshot(view.snapshot, view.liveMode);
  el("loadingState").hidden = true;
  el("errorState").hidden = true;
  el("appContent").hidden = false;
}

function el<T extends HTMLElement>(id: string): T {
  const node = document.getElementById(id);
  if (!node) throw new Error(`Missing DOM node #${id}`);
  return node as T;
}

function tr(key: TranslationKey): string {
  return t(state.locale, key);
}

function setTheme(theme: "light" | "dark"): void {
  document.documentElement.setAttribute("data-theme", theme);
  const toggle = el<HTMLButtonElement>("themeToggle");
  const isDark = theme === "dark";
  toggle.textContent = isDark ? tr("themeLight") : tr("themeDark");
  toggle.setAttribute("aria-pressed", String(isDark));
  toggle.setAttribute("aria-label", isDark ? tr("themeToLightAria") : tr("themeToDarkAria"));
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

function applyStaticTranslations(): void {
  document.documentElement.lang = state.locale;
  document.title = tr("docTitle");
  document.querySelectorAll<HTMLElement>("[data-i18n]").forEach((node) => {
    const key = node.dataset.i18n as TranslationKey;
    node.textContent = tr(key);
  });
  document.querySelectorAll<HTMLInputElement>("[data-i18n-placeholder]").forEach((node) => {
    const key = node.dataset.i18nPlaceholder as TranslationKey;
    node.placeholder = tr(key);
  });
  const langToggle = el<HTMLButtonElement>("langToggle");
  langToggle.textContent = tr("langToggleLabel");
  langToggle.setAttribute("aria-label", tr("langToggleAria"));
  el<HTMLButtonElement>("closeDialogBtn").setAttribute("aria-label", tr("closeDialogAria"));
  const currentTheme = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
  setTheme(currentTheme);
  if (state.view.kind === "loading") {
    el("runtimeBadge").textContent = tr("runtimeLoading");
  }
}

function setLocale(locale: Locale): void {
  state.locale = locale;
  try {
    localStorage.setItem("axion_lang", locale);
  } catch {
    void 0;
  }
  applyStaticTranslations();
  if (state.view.kind === "ready") {
    renderSnapshot(state.view.snapshot, state.view.liveMode);
  }
  if (state.lastCleanReport) {
    renderCleanReport(state.lastCleanReport);
  }
}

function initLocale(): void {
  let saved: string | null = null;
  try {
    saved = localStorage.getItem("axion_lang");
  } catch {
    saved = null;
  }
  state.locale = saved === "es" ? "es" : "en";
  applyStaticTranslations();
}

function stockBadgeClass(status: ProductMetric["stock_status"]): string {
  if (status === "critical") return "tag tag-danger";
  if (status === "low") return "tag tag-warn";
  return "tag tag-ok";
}

function localizedStock(status: ProductMetric["stock_status"]): string {
  if (status === "critical") return tr("stockCritical").toLowerCase();
  if (status === "low") return tr("stockLow").toLowerCase();
  return tr("stockHealthy").toLowerCase();
}

function segmentBadgeClass(seg: string): string {
  if (seg === "vip") return "tag tag-ok";
  if (seg === "inactive") return "tag tag-warn";
  return "tag tag-neutral";
}

function localizedSegment(seg: string): string {
  if (seg === "vip") return tr("segVip").toUpperCase();
  if (seg === "active") return tr("segActive").toUpperCase();
  if (seg === "new") return tr("segNew").toUpperCase();
  if (seg === "inactive") return tr("segInactive").toUpperCase();
  return seg.toUpperCase();
}

function renderOverview(snap: AnalyticsSnapshot, liveMode: boolean): void {
  el("datasetNotice").textContent = tr("datasetNotice");
  el("snapshotMeta").textContent = `${tr("metaEngine")}: ${snap.metadata.database_engine} | ${tr("metaSchema")} v${snap.metadata.schema_version} | ${tr("metaGenerated")}: ${snap.metadata.generated_at}`;
  el("runtimeBadge").textContent = liveMode ? tr("runtimeLive") : tr("runtimeStatic");

  el("kpiRevenue").textContent = moneyFmt.format(snap.kpis.total_revenue);
  el("kpiProfit").textContent = moneyFmt.format(snap.kpis.gross_profit);
  el("kpiMargin").textContent = `${snap.kpis.gross_margin_pct.toFixed(1)}%`;
  el("kpiAov").textContent = moneyFmt.format(snap.kpis.avg_order_value);

  el("kpiOrders").textContent = intFmt.format(snap.kpis.total_orders);
  el("kpiUnits").textContent = intFmt.format(snap.kpis.units_sold);
  el("kpiShoppers").textContent = `${intFmt.format(snap.kpis.active_shoppers)} / ${intFmt.format(snap.kpis.total_customers)}`;
  el("kpiViews").textContent = intFmt.format(snap.kpis.total_views);
  el("kpiViewToCart").textContent = `${snap.kpis.view_to_cart_rate.toFixed(1)}%`;
  el("kpiLowStock").textContent = `${snap.kpis.low_stock_products} (${snap.kpis.critical_stock_products} ${tr("kpiCritSuffix")})`;
}

function renderTrends(snap: AnalyticsSnapshot): void {
  renderTrendChart(el("trendChart"), snap.daily_trend, state.trendMetric, el("chartReadout"), {
    peak: tr("chartPeak"),
    orders: tr("chartOrdersUnit"),
    views: tr("chartViewsUnit")
  });
  renderCategoryBars(el("categoryBars"), snap.categories);
  el("abandonedSummary").textContent = `${snap.kpis.abandoned_carts} ${tr("abandonedLabel")} (${moneyFmt.format(snap.kpis.abandoned_value)})`;

  const funnel = el("funnelSummary");
  const steps: [string, string][] = [
    [tr("funnelViews"), intFmt.format(snap.kpis.total_views)],
    [tr("funnelCartAdds"), `${intFmt.format(snap.kpis.total_cart_adds)} (${snap.kpis.view_to_cart_rate.toFixed(1)}%)`],
    [tr("funnelUnitsSold"), `${intFmt.format(snap.kpis.units_sold)} (${snap.kpis.cart_to_order_rate.toFixed(1)}%)`]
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
  allOpt.textContent = tr("filterAllCategories");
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
  sub.textContent = `${tr("dialogSubcategory")}: ${product.subcategory}. ${tr("dialogMarginUnit")}: ${moneyFmt.format(product.unit_price - product.unit_cost)}.`;
  const tag = document.createElement("span");
  tag.className = stockBadgeClass(product.stock_status);
  tag.textContent = `${tr("dialogStock")} ${localizedStock(product.stock_status)}: ${product.stock_qty} ${tr("dialogUnitsReorder")} ${product.reorder_point})`;
  heroMeta.append(sub, tag);
  hero.append(img, heroMeta);

  const metrics = document.createElement("dl");
  metrics.className = "dialog-metrics";
  const entries: [string, string][] = [
    [tr("dialogUnitPrice"), moneyFmt.format(product.unit_price)],
    [tr("dialogUnitCost"), moneyFmt.format(product.unit_cost)],
    [tr("thRevenue"), moneyFmt.format(product.revenue)],
    [tr("dialogGrossProfit"), moneyFmt.format(product.gross_profit)],
    [tr("dialogViewsCart"), `${product.views} / ${product.cart_adds}`],
    [tr("dialogDaysCover"), product.days_of_cover >= 999 ? tr("dialogNoVelocity") : `${product.days_of_cover.toFixed(1)} d`]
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

  el("catalogCount").textContent = `${tr("showingPrefix")} ${items.length} ${tr("showingMid")} ${snap.products.length} ${tr("showingSuffix")}`;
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
      const trEl = document.createElement("tr");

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
      stockTag.textContent = `${p.stock_qty} ${localizedStock(p.stock_status)}`;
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
      btn.textContent = tr("detailsBtn");
      btn.setAttribute("aria-label", `${tr("inspectAriaPrefix")} ${p.name}`);
      btn.addEventListener("click", () => openProductDialog(p, btn));
      actionTd.appendChild(btn);

      trEl.append(prodTd, catTd, priceTd, stockTd, viewsTd, unitsTd, convTd, revTd, actionTd);
      return trEl;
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
      name.textContent = `${localizedSegment(seg.segment)} (${seg.share_pct.toFixed(1)}%)`;
      const count = document.createElement("p");
      count.className = "segment-count";
      count.textContent = `${seg.customers} ${tr("accountsSuffix")}`;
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
      const trEl = document.createElement("tr");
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
      tag.textContent = localizedSegment(c.segment);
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
      recTd.textContent = c.orders_count > 0 ? `${c.recency_days} d` : tr("recencyNone");

      trEl.append(nameTd, countryTd, segTd, ordTd, viewTd, aovTd, spendTd, recTd);
      return trEl;
    })
  );
}

function renderAudit(snap: AnalyticsSnapshot): void {
  el("auditBody").replaceChildren(
    ...snap.ingestion_runs.map((run) => {
      const trEl = document.createElement("tr");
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
        trEl.appendChild(td);
      });
      return trEl;
    })
  );
}

function renderCleanReport(report: CleaningReport): void {
  state.lastCleanReport = report;
  el("cleanEmpty").hidden = true;
  el("cleanResults").hidden = false;
  el("cleanTablesPanel").hidden = false;

  el("statRead").textContent = String(report.rows_read);
  el("statAccepted").textContent = String(report.rows_accepted);
  el("statDedup").textContent = String(report.rows_deduplicated);
  el("statRejected").textContent = String(report.rows_rejected);

  el<HTMLButtonElement>("downloadCleanedBtn").disabled = report.valid_rows.length === 0;
  el<HTMLButtonElement>("downloadQuarantineBtn").disabled = report.rejected_rows.length === 0;

  const qBody = el("quarantineBody");
  if (report.rejected_rows.length === 0) {
    const trEl = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 3;
    td.textContent = tr("zeroQuarantined");
    trEl.appendChild(td);
    qBody.replaceChildren(trEl);
  } else {
    qBody.replaceChildren(
      ...report.rejected_rows.map((item) => {
        const trEl = document.createElement("tr");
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
        trEl.append(rTd, fTd, mTd);
        return trEl;
      })
    );
  }

  const cBody = el("cleanedBody");
  if (report.valid_rows.length === 0) {
    const trEl = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 7;
    td.textContent = tr("zeroAccepted");
    trEl.appendChild(td);
    cBody.replaceChildren(trEl);
  } else {
    cBody.replaceChildren(
      ...report.valid_rows.map((row) => {
        const trEl = document.createElement("tr");
        const cells = [row.order_code, row.order_date, row.customer_email, row.sku, String(row.quantity), moneyFmt.format(row.line_total), row.status];
        cells.forEach((value, idx) => {
          const td = document.createElement("td");
          if (idx === 4 || idx === 5) td.className = "num";
          if (idx === 0 || idx === 1 || idx === 3 || idx === 6) td.classList.add("cell-nowrap");
          if (idx === 0 || idx === 3) {
            const span = document.createElement("span");
            span.className = "mono-meta";
            span.textContent = value;
            td.appendChild(span);
          } else {
            td.textContent = value;
          }
          trEl.appendChild(td);
        });
        return trEl;
      })
    );
  }
}

// Route dry-run validation to FastAPI when live or browser CSV engine when static; only live mode may commit to SQLite.
async function executeIngest(dryRun: boolean): Promise<void> {
  const snap = currentSnapshot();
  if (!snap) return;
  const liveMode = isLiveMode();
  const feedback = el("pipelineFeedback");
  const textarea = el<HTMLTextAreaElement>("csvPreviewText");
  const commitBtn = el<HTMLButtonElement>("commitIngestBtn");
  const isXlsx = Boolean(state.uploadedFile && state.uploadedFile.name.toLowerCase().endsWith(".xlsx"));

  if (!dryRun && !liveMode) {
    feedback.textContent = tr("msgCommitRequiresLive");
    return;
  }

  if (isXlsx && state.uploadedFile) {
    if (!liveMode) {
      feedback.textContent = `${state.uploadedFile.name}: ${tr("msgXlsxRequiresLive")}`;
      return;
    }
    feedback.textContent = dryRun ? tr("msgUploadingXlsx") : tr("msgCommittingXlsx");
    const form = new FormData();
    form.append("file", state.uploadedFile);
    try {
      const resp = await fetch(`/api/v1/ingest?dry_run=${String(dryRun)}`, { method: "POST", body: form });
      if (!resp.ok) {
        const errBody = await resp.json().catch(() => ({ detail: resp.statusText }));
        feedback.textContent = `Validation failed: ${errBody.detail ?? resp.statusText}`;
        return;
      }
      const report = (await resp.json()) as CleaningReport;
      if (report.rows_read === 0) {
        feedback.textContent = tr("msgNoXlsxRows");
        return;
      }
      renderCleanReport(report);
      if (dryRun) {
        commitBtn.disabled = report.rows_accepted === 0;
        feedback.textContent = `${tr("msgValidatedLive")}: ${report.filename} (${report.rows_accepted} ${tr("statAccepted").toLowerCase()}, ${report.rows_deduplicated} ${tr("statDedup").toLowerCase()}, ${report.rows_rejected} ${tr("statRejected").toLowerCase()}).`;
      } else {
        commitBtn.disabled = true;
        await refreshLiveSnapshot();
        feedback.textContent = `${tr("msgCommitted")}: ${report.orders_inserted ?? 0} (${report.filename}, ${report.rows_rejected} ${tr("statRejected").toLowerCase()}).`;
      }
      return;
    } catch (err) {
      feedback.textContent = `Request failed: ${err instanceof Error ? err.message : "network error"}`;
      return;
    }
  }

  const rawText = textarea.value.trim();
  if (!rawText) {
    feedback.textContent = tr("msgNeedInput");
    return;
  }

  const fileName = state.uploadedFile ? state.uploadedFile.name : "messy_orders_sample.csv";

  if (liveMode) {
    const form = new FormData();
    form.append("file", new Blob([rawText], { type: "text/csv" }), fileName);
    try {
      const resp = await fetch(`/api/v1/ingest?dry_run=${String(dryRun)}`, { method: "POST", body: form });
      if (!resp.ok) {
        const errBody = await resp.json().catch(() => ({ detail: resp.statusText }));
        feedback.textContent = `Validation failed: ${errBody.detail ?? resp.statusText}`;
        return;
      }
      const report = (await resp.json()) as CleaningReport;
      if (report.rows_read === 0) {
        commitBtn.disabled = true;
        feedback.textContent = tr("msgNoCsvRows");
        return;
      }
      renderCleanReport(report);
      if (dryRun) {
        commitBtn.disabled = report.rows_accepted === 0;
        feedback.textContent = `${tr("msgValidatedLive")}: ${report.filename} (${report.rows_accepted} ${tr("statAccepted").toLowerCase()}, ${report.rows_deduplicated} ${tr("statDedup").toLowerCase()}, ${report.rows_rejected} ${tr("statRejected").toLowerCase()}).`;
      } else {
        commitBtn.disabled = true;
        await refreshLiveSnapshot();
        feedback.textContent = `${tr("msgCommitted")}: ${report.orders_inserted ?? 0} (${report.filename}, ${report.rows_rejected} ${tr("statRejected").toLowerCase()}).`;
      }
      return;
    } catch (err) {
      const detail = err instanceof Error ? err.message : "network error";
      if (!dryRun) {
        feedback.textContent = `${tr("msgCommitOffline")} (${detail})`;
        return;
      }
      feedback.textContent = `${tr("msgFallbackBrowser")} (${detail})`;
    }
  }

  const validSkus = new Set(snap.products.map((p) => p.sku.toUpperCase()));
  const report = cleanCsvText(rawText, validSkus, fileName);
  if (report.rows_read === 0) {
    commitBtn.disabled = true;
    feedback.textContent = tr("msgNoCsvRows");
    return;
  }
  renderCleanReport(report);
  feedback.textContent = `${tr("msgValidatedBrowser")}: ${report.filename} (${report.rows_accepted} ${tr("statAccepted").toLowerCase()}, ${report.rows_deduplicated} ${tr("statDedup").toLowerCase()}, ${report.rows_rejected} ${tr("statRejected").toLowerCase()}).`;
}

function renderSnapshot(loaded: AnalyticsSnapshot, liveMode: boolean): void {
  populateCategoryOptions(loaded);
  renderOverview(loaded, liveMode);
  renderTrends(loaded);
  renderCatalog(loaded);
  renderCustomers(loaded);
  renderAudit(loaded);
  const commitBtn = el<HTMLButtonElement>("commitIngestBtn");
  commitBtn.hidden = !liveMode;
  if (!liveMode) commitBtn.disabled = true;
}

async function refreshLiveSnapshot(): Promise<void> {
  const resp = await fetch("/api/v1/snapshot");
  if (!resp.ok) {
    throw new Error(`Snapshot refresh failed with HTTP ${resp.status}`);
  }
  const contentType = resp.headers.get("content-type") ?? "";
  if (!contentType.includes("application/json")) {
    throw new Error(`Snapshot refresh expected JSON, got '${contentType || "unknown"}'`);
  }
  const parsed = (await resp.json()) as Partial<AnalyticsSnapshot>;
  if (!parsed || typeof parsed !== "object" || !("kpis" in parsed) || !("products" in parsed)) {
    throw new Error("Snapshot refresh payload is missing required analytics fields");
  }
  applyViewState({ kind: "ready", snapshot: parsed as AnalyticsSnapshot, liveMode: true });
}

// Probe live FastAPI backend with Content-Type/schema guards; degrade cleanly to static snapshot on Cloudflare Workers.
async function loadData(): Promise<void> {
  applyViewState({ kind: "loading" });

  try {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 2200);
    const resp = await fetch("/api/v1/snapshot", { signal: ctrl.signal });
    clearTimeout(timer);
    const contentType = resp.headers.get("content-type") ?? "";
    if (resp.ok && contentType.includes("application/json")) {
      const candidate = (await resp.json()) as Partial<AnalyticsSnapshot>;
      if (candidate && typeof candidate === "object" && "kpis" in candidate && "products" in candidate) {
        applyViewState({ kind: "ready", snapshot: candidate as AnalyticsSnapshot, liveMode: true });
        return;
      }
    }
  } catch {
    void 0;
  }

  try {
    const fallback = await fetch("/data/analytics_snapshot.json");
    if (!fallback.ok) {
      throw new Error(`Static snapshot returned HTTP ${fallback.status}`);
    }
    const loaded = (await fallback.json()) as AnalyticsSnapshot;
    applyViewState({ kind: "ready", snapshot: loaded, liveMode: false });
  } catch (err) {
    applyViewState({
      kind: "error",
      message: err instanceof Error ? err.message : tr("errorCopy")
    });
  }
}

function bindEvents(): void {
  el("langToggle").addEventListener("click", () => {
    setLocale(state.locale === "en" ? "es" : "en");
  });

  el("themeToggle").addEventListener("click", () => {
    const cur = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
    setTheme(cur === "dark" ? "light" : "dark");
  });

  el("retryBtn").addEventListener("click", () => {
    void loadData();
  });

  el("exportProductsBtn").addEventListener("click", () => {
    const snap = currentSnapshot();
    if (!snap) return;
    const rows = snap.products as unknown as Record<string, unknown>[];
    triggerCsvDownload("axion_products.csv", serializeCsv(Object.keys(rows[0] ?? {}), rows));
  });

  el("exportCustomersBtn").addEventListener("click", () => {
    const snap = currentSnapshot();
    if (!snap) return;
    const rows = snap.customers as unknown as Record<string, unknown>[];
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
      const snap = currentSnapshot();
      if (snap) {
        renderTrendChart(el("trendChart"), snap.daily_trend, metric, el("chartReadout"), {
          peak: tr("chartPeak"),
          orders: tr("chartOrdersUnit"),
          views: tr("chartViewsUnit")
        });
      }
    });
  });

  const refreshCatalog = () => {
    const snap = currentSnapshot();
    if (snap) renderCatalog(snap);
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
      const snap = currentSnapshot();
      if (snap) renderCustomers(snap);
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
    const snap = currentSnapshot();
    if (!snap) return;
    state.uploadedFile = null;
    el<HTMLInputElement>("csvFileInput").value = "";
    el<HTMLButtonElement>("commitIngestBtn").disabled = true;
    el<HTMLTextAreaElement>("csvPreviewText").value = snap.sample_messy_csv;
    el("pipelineFeedback").textContent = tr("msgSampleLoaded");
  });

  el<HTMLInputElement>("csvFileInput").addEventListener("change", async (e) => {
    const input = e.target as HTMLInputElement;
    const file = input.files?.[0] ?? null;
    state.uploadedFile = file;
    el<HTMLButtonElement>("commitIngestBtn").disabled = true;
    if (!file) return;
    if (file.name.toLowerCase().endsWith(".xlsx")) {
      el<HTMLTextAreaElement>("csvPreviewText").value = "";
      el("pipelineFeedback").textContent = isLiveMode()
        ? `${tr("msgLoadedFile")} ${file.name}. ${tr("msgSelectedXlsxLive")}`
        : `${file.name}: ${tr("msgXlsxRequiresLive")}`;
      return;
    }
    const text = await file.text();
    el<HTMLTextAreaElement>("csvPreviewText").value = text;
    el("pipelineFeedback").textContent = `${tr("msgLoadedFile")} ${file.name} (${file.size} bytes).`;
  });

  el("runCleanBtn").addEventListener("click", () => {
    void executeIngest(true);
  });

  el("commitIngestBtn").addEventListener("click", () => {
    void executeIngest(false);
  });

  el("downloadCleanedBtn").addEventListener("click", () => {
    const first = state.lastCleanReport?.valid_rows[0];
    if (!state.lastCleanReport || !first) return;
    const rows = state.lastCleanReport.valid_rows as unknown as Record<string, unknown>[];
    triggerCsvDownload("axion_cleaned_orders.csv", serializeCsv(Object.keys(first), rows));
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
initLocale();
bindEvents();
void loadData();
