/* Axion Store — Interactive Static Analytics Dashboard (Vanilla JS + Inline SVG) */

(function () {
  "use strict";

  const state = {
    snapshot: null,
    selectedCategory: "all",
    productQuery: "",
    productSort: "views",
    selectedSegment: "all",
    userQuery: "",
    userSortKey: "total_spent",
    userSortDir: "desc",
  };

  const fmtCurrency = (val) =>
    "$" +
    Number(val || 0).toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });

  const fmtNumber = (val) => Number(val || 0).toLocaleString("en-US");

  const escapeHtml = (str) =>
    String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  function downloadCsv(filename, columns, rows) {
    const csvEscape = (value) => {
      const s = String(value ?? "");
      if (/[",\n\r]/.test(s)) {
        return '"' + s.replace(/"/g, '""') + '"';
      }
      return s;
    };
    const header = columns.map((c) => csvEscape(c.label)).join(",");
    const body = rows
      .map((row) => columns.map((c) => csvEscape(row[c.key])).join(","))
      .join("\n");
    const blob = new Blob([header + "\n" + body + "\n"], {
      type: "text/csv;charset=utf-8;",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  function initTheme() {
    const saved = localStorage.getItem("axion-demo-theme") || "dark";
    applyTheme(saved);
    const btn = document.getElementById("themeToggle");
    if (btn) {
      btn.addEventListener("click", () => {
        const next =
          document.documentElement.getAttribute("data-theme") === "dark"
            ? "light"
            : "dark";
        applyTheme(next);
        localStorage.setItem("axion-demo-theme", next);
      });
    }
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    const label = document.getElementById("themeToggleLabel");
    if (label) {
      label.textContent = theme === "dark" ? "Light Mode" : "Dark Mode";
    }
  }

  function getFilteredProducts() {
    if (!state.snapshot) return [];
    const q = state.productQuery.trim().toLowerCase();
    const list = state.snapshot.products.filter((p) => {
      const catMatch =
        state.selectedCategory === "all" || p.category === state.selectedCategory;
      const queryMatch =
        !q ||
        p.name.toLowerCase().includes(q) ||
        p.category.toLowerCase().includes(q) ||
        p.subcategory.toLowerCase().includes(q);
      return catMatch && queryMatch;
    });

    list.sort((a, b) => {
      if (state.productSort === "stock_asc") {
        return a.stock - b.stock || b.views - a.views;
      }
      const key = state.productSort;
      return (b[key] || 0) - (a[key] || 0);
    });
    return list;
  }

  function getFilteredUsers() {
    if (!state.snapshot) return [];
    const q = state.userQuery.trim().toLowerCase();
    const list = state.snapshot.users.filter((u) => {
      const segMatch =
        state.selectedSegment === "all" || u.segment === state.selectedSegment;
      const qMatch =
        !q ||
        u.name.toLowerCase().includes(q) ||
        u.email.toLowerCase().includes(q);
      return segMatch && qMatch;
    });

    const key = state.userSortKey;
    const dir = state.userSortDir === "asc" ? 1 : -1;
    list.sort((a, b) => {
      const va = a[key];
      const vb = b[key];
      if (typeof va === "string" || typeof vb === "string") {
        return String(va).localeCompare(String(vb)) * dir;
      }
      return ((va || 0) - (vb || 0)) * dir;
    });
    return list;
  }

  function renderKpis() {
    const kpis = state.snapshot.kpis;
    const grid = document.getElementById("kpiGrid");
    const activeCat =
      state.selectedCategory === "all"
        ? null
        : state.snapshot.categories.find(
            (c) => c.category === state.selectedCategory
          );

    const cards = activeCat
      ? [
          {
            label: `${activeCat.category} Revenue`,
            value: fmtCurrency(activeCat.revenue),
            sub: `${activeCat.revenue_share_pct}% of store GMV`,
            accent: "var(--emerald)",
          },
          {
            label: "Category Orders",
            value: fmtNumber(activeCat.orders),
            sub: `${fmtNumber(activeCat.units_sold)} hardware units sold`,
            accent: "var(--primary)",
          },
          {
            label: "Product Views",
            value: fmtNumber(activeCat.views),
            sub: `${fmtNumber(activeCat.cart_adds)} cart additions`,
            accent: "var(--cyan)",
          },
          {
            label: "Cart Conversion",
            value: `${activeCat.conversion_pct}%`,
            sub: `${activeCat.abandoned_units} abandoned (${fmtCurrency(activeCat.abandoned_value)})`,
            accent: "var(--violet)",
          },
          {
            label: "Active SKUs",
            value: fmtNumber(activeCat.active_products),
            sub: `${activeCat.out_of_stock} out of stock`,
            accent: "var(--amber)",
          },
          {
            label: "Active Shoppers",
            value: `${kpis.active_shoppers} / ${kpis.customer_accounts}`,
            sub: `${kpis.total_users} total accounts (incl. admin)`,
            accent: "var(--rose)",
          },
        ]
      : [
          {
            label: "Gross Revenue",
            value: fmtCurrency(kpis.total_revenue),
            sub: `Avg order value: ${fmtCurrency(kpis.avg_order_value)}`,
            accent: "var(--emerald)",
          },
          {
            label: "Completed Orders",
            value: fmtNumber(kpis.total_orders),
            sub: `${fmtNumber(kpis.units_sold)} hardware units shipped`,
            accent: "var(--primary)",
          },
          {
            label: "Active Shoppers",
            value: `${kpis.active_shoppers} / ${kpis.customer_accounts}`,
            sub: `${kpis.total_users} total accounts (incl. demo admin)`,
            accent: "var(--violet)",
          },
          {
            label: "Product Views",
            value: fmtNumber(kpis.total_views),
            sub: `View-to-cart rate: ${kpis.view_to_cart_rate}%`,
            accent: "var(--cyan)",
          },
          {
            label: "Cart Conversion",
            value: `${kpis.cart_conversion_rate}%`,
            sub: `${kpis.abandoned_carts} abandoned (${fmtCurrency(kpis.abandoned_value)})`,
            accent: "var(--amber)",
          },
          {
            label: "Wallet Liquidity",
            value: fmtCurrency(kpis.wallet_balance_total),
            sub: `Top-ups: ${fmtCurrency(kpis.wallet_topups_total)}`,
            accent: "var(--rose)",
          },
        ];

    grid.innerHTML = cards
      .map(
        (c) => `
      <div class="kpi-card" style="--accent:${c.accent}">
        <span class="kpi-label">${escapeHtml(c.label)}</span>
        <strong class="kpi-value">${escapeHtml(c.value)}</strong>
        <span class="kpi-sub">${escapeHtml(c.sub)}</span>
      </div>
    `
      )
      .join("");
  }

  function renderCategoryPills() {
    const container = document.getElementById("categoryPills");
    const categories = state.snapshot.categories;
    const allChip = `<button type="button" class="chip ${
      state.selectedCategory === "all" ? "active" : ""
    }" data-category="all">All Categories</button>`;

    const catChips = categories
      .map(
        (cat) => `
      <button type="button" class="chip ${
        state.selectedCategory === cat.category ? "active" : ""
      }" data-category="${escapeHtml(cat.category)}">
        ${escapeHtml(cat.category)}
      </button>
    `
      )
      .join("");

    container.innerHTML = allChip + catChips;
    container.querySelectorAll(".chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedCategory = btn.dataset.category;
        renderInteractiveViews();
      });
    });
  }

  function renderTrendChart() {
    const wrap = document.getElementById("trendChart");
    const trend = state.snapshot.daily_trend || [];
    if (!trend.length) {
      wrap.innerHTML = `<p class="empty-state">No trend data available.</p>`;
      return;
    }

    const width = 640;
    const height = 225;
    const pad = { top: 18, right: 20, bottom: 28, left: 46 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    const maxRev = Math.max(...trend.map((d) => d.revenue), 100);
    const maxViews = Math.max(...trend.map((d) => d.views), 10);
    const stepX = plotW / trend.length;
    const barW = Math.max(6, stepX * 0.62);

    const barsSvg = trend
      .map((d, i) => {
        const barH = (d.revenue / maxRev) * plotH;
        const x = pad.left + i * stepX + (stepX - barW) / 2;
        const y = pad.top + plotH - barH;
        return `<rect class="trend-bar" data-idx="${i}" x="${x.toFixed(1)}" y="${y.toFixed(
          1
        )}" width="${barW.toFixed(1)}" height="${Math.max(2, barH).toFixed(
          1
        )}" rx="3" fill="var(--primary)" opacity="0.72"></rect>`;
      })
      .join("");

    const linePoints = trend
      .map((d, i) => {
        const cx = pad.left + i * stepX + stepX / 2;
        const cy = pad.top + plotH - (d.views / maxViews) * plotH;
        return `${cx.toFixed(1)},${cy.toFixed(1)}`;
      })
      .join(" ");

    const dotsSvg = trend
      .map((d, i) => {
        const cx = pad.left + i * stepX + stepX / 2;
        const cy = pad.top + plotH - (d.views / maxViews) * plotH;
        return `<circle class="trend-dot" data-idx="${i}" cx="${cx.toFixed(
          1
        )}" cy="${cy.toFixed(1)}" r="3.2" fill="var(--cyan)" stroke="var(--bg-elev)" stroke-width="1.4"></circle>`;
      })
      .join("");

    const yTicks = [0, 0.5, 1]
      .map((ratio) => {
        const y = pad.top + plotH - ratio * plotH;
        const val = Math.round(maxRev * ratio);
        return `
          <line x1="${pad.left}" y1="${y.toFixed(1)}" x2="${width - pad.right}" y2="${y.toFixed(
          1
        )}" stroke="var(--border)" stroke-dasharray="3 4" opacity="0.75"></line>
          <text x="${pad.left - 6}" y="${(y + 4).toFixed(
          1
        )}" text-anchor="end" fill="var(--text-muted)" font-size="10">$${val >= 1000 ? (val / 1000).toFixed(1) + "k" : val}</text>
        `;
      })
      .join("");

    const xLabelIdxs = [0, Math.floor(trend.length / 2), trend.length - 1];
    const xLabels = xLabelIdxs
      .map((idx) => {
        const cx = pad.left + idx * stepX + stepX / 2;
        return `<text x="${cx.toFixed(1)}" y="${height - 6}" text-anchor="middle" fill="var(--text-muted)" font-size="10">${trend[idx].date.slice(5)}</text>`;
      })
      .join("");

    const total30dRev = trend.reduce((acc, d) => acc + d.revenue, 0);
    const total30dViews = trend.reduce((acc, d) => acc + d.views, 0);
    document.getElementById(
      "trendSummaryPill"
    ).textContent = `${fmtCurrency(total30dRev)} · ${fmtNumber(total30dViews)} views`;

    const peakDay = trend.reduce(
      (best, cur) => (cur.revenue > best.revenue ? cur : best),
      trend[0]
    );

    wrap.innerHTML = `
      <svg class="trend-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="30-day revenue and product views chart">
        ${yTicks}
        ${barsSvg}
        <polyline fill="none" stroke="var(--cyan)" stroke-width="2.2" points="${linePoints}"></polyline>
        ${dotsSvg}
        ${xLabels}
      </svg>
      <div class="trend-legend">
        <span><i class="legend-dot" style="background:var(--primary)"></i>Daily Revenue (USD)</span>
        <span><i class="legend-dot" style="background:var(--cyan)"></i>Product Page Views</span>
      </div>
      <div class="chart-tooltip" id="trendTooltip">
        <span><strong>Peak day (${peakDay.date}):</strong> ${fmtCurrency(peakDay.revenue)} across ${peakDay.orders} orders</span>
        <span>${peakDay.views} views · ${peakDay.units_sold} units</span>
      </div>
    `;

    const tooltip = document.getElementById("trendTooltip");
    const updateTooltip = (idx) => {
      const d = trend[idx];
      if (!d || !tooltip) return;
      tooltip.innerHTML = `
        <span><strong>${d.date}:</strong> ${fmtCurrency(d.revenue)} (${d.orders} orders)</span>
        <span>${d.views} views · ${d.units_sold} units sold</span>
      `;
    };

    wrap.querySelectorAll("[data-idx]").forEach((el) => {
      el.addEventListener("mouseenter", () => updateTooltip(Number(el.dataset.idx)));
      el.addEventListener("click", () => updateTooltip(Number(el.dataset.idx)));
    });
  }

  function renderCategoryBars() {
    const container = document.getElementById("categoryBars");
    const cats = state.snapshot.categories;
    const maxRev = Math.max(...cats.map((c) => c.revenue), 1);
    document.getElementById(
      "categoryTotalPill"
    ).textContent = `${cats.length} categories`;

    container.innerHTML = cats
      .map((cat) => {
        const pct = Math.max(4, Math.round((cat.revenue / maxRev) * 100));
        const selected = state.selectedCategory === cat.category;
        return `
          <button type="button" class="cat-row ${selected ? "selected" : ""}" data-category="${escapeHtml(cat.category)}">
            <div class="cat-row-top">
              <span class="cat-row-name">${escapeHtml(cat.category)}</span>
              <span class="cat-row-metrics">
                <strong>${fmtCurrency(cat.revenue)}</strong> (${cat.revenue_share_pct}%) &middot; ${cat.conversion_pct}% conv
              </span>
            </div>
            <div class="bar-track">
              <div class="bar-fill" style="width:${pct}%"></div>
            </div>
          </button>
        `;
      })
      .join("");

    container.querySelectorAll(".cat-row").forEach((row) => {
      row.addEventListener("click", () => {
        const target = row.dataset.category;
        state.selectedCategory =
          state.selectedCategory === target ? "all" : target;
        renderInteractiveViews();
      });
    });

    const kpis = state.snapshot.kpis;
    document.getElementById("funnelBox").innerHTML = `
      <div class="funnel-step">
        <strong>${fmtNumber(kpis.total_views)}</strong>
        <span>Product Views</span>
      </div>
      <div class="funnel-step">
        <strong>${fmtNumber(kpis.total_cart_adds)}</strong>
        <span>Cart Adds (${kpis.view_to_cart_rate}%)</span>
      </div>
      <div class="funnel-step">
        <strong>${fmtNumber(kpis.units_sold)}</strong>
        <span>Units Sold (${kpis.cart_conversion_rate}%)</span>
      </div>
    `;
  }

  function renderProducts() {
    const grid = document.getElementById("productGrid");
    const list = getFilteredProducts();
    const maxViews = Math.max(...state.snapshot.products.map((p) => p.views), 1);

    document.getElementById(
      "productCountLabel"
    ).textContent = `Showing ${list.length} of ${state.snapshot.products.length} hardware SKUs`;
    document.getElementById("activeCategoryPill").textContent =
      state.selectedCategory === "all"
        ? "Filter: All Categories"
        : `Filter: ${state.selectedCategory}`;

    if (!list.length) {
      grid.innerHTML = `<div class="empty-state">No hardware products match your current filter.</div>`;
      return;
    }

    grid.innerHTML = list
      .map((p) => {
        const viewBar = Math.max(8, Math.round((p.views / maxViews) * 100));
        const stockClass = p.low_stock ? "stock-low" : "stock-ok";
        const stockLabel = p.low_stock ? `Low stock: ${p.stock}` : `Stock: ${p.stock}`;
        return `
          <article class="product-card">
            <div class="product-top">
              <img src="${escapeHtml(p.thumbnail)}" alt="${escapeHtml(p.name)}" class="product-thumb" loading="lazy" width="68" height="68">
              <div class="product-info">
                <h3 class="product-name" title="${escapeHtml(p.name)}">${escapeHtml(p.name)}</h3>
                <div class="product-cat">${escapeHtml(p.category)} &middot; ${escapeHtml(p.subcategory)}</div>
              </div>
            </div>
            <div class="product-price-row">
              <span class="product-price">${fmtCurrency(p.price)}</span>
              <span class="stock-badge ${stockClass}">${stockLabel}</span>
            </div>
            <div class="product-metrics">
              <div><strong>${fmtNumber(p.views)}</strong><span>Views</span></div>
              <div><strong>${fmtNumber(p.units_sold)}</strong><span>Sold</span></div>
              <div><strong>${fmtCurrency(p.revenue)}</strong><span>Revenue</span></div>
            </div>
            <div class="bar-track" title="${p.views} views · ${p.conversion_pct}% cart conversion">
              <div class="bar-fill" style="width:${viewBar}%"></div>
            </div>
          </article>
        `;
      })
      .join("");
  }

  function renderSegmentPills() {
    const container = document.getElementById("segmentPills");
    const segs = state.snapshot.segments;
    const allChip = `<button type="button" class="chip ${
      state.selectedSegment === "all" ? "active" : ""
    }" data-segment="all">All (${state.snapshot.users.length})</button>`;

    const chips = segs
      .map(
        (s) => `
      <button type="button" class="chip ${
        state.selectedSegment === s.segment ? "active" : ""
      }" data-segment="${escapeHtml(s.segment)}">
        ${escapeHtml(s.segment.toUpperCase())} (${s.users})
      </button>
    `
      )
      .join("");

    container.innerHTML = allChip + chips;
    container.querySelectorAll(".chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedSegment = btn.dataset.segment;
        renderSegmentPills();
        renderUserTable();
      });
    });
  }

  function renderUserTable() {
    const tbody = document.getElementById("userTableBody");
    const footer = document.getElementById("userTableFooter");
    const users = getFilteredUsers();

    if (!users.length) {
      tbody.innerHTML = `<tr><td colspan="9" class="empty-state">No synthetic shoppers match the active filters.</td></tr>`;
      footer.textContent = "0 shoppers displayed";
      return;
    }

    tbody.innerHTML = users
      .map(
        (u) => `
      <tr>
        <td>
          <span class="shopper-name">${escapeHtml(u.name)}</span>
          <span class="shopper-email">${escapeHtml(u.email)}</span>
        </td>
        <td><span class="seg-badge seg-${escapeHtml(u.segment)}">${escapeHtml(u.segment)}</span></td>
        <td class="num">${fmtNumber(u.orders)}</td>
        <td class="num"><strong>${fmtCurrency(u.total_spent)}</strong></td>
        <td class="num">${fmtCurrency(u.avg_ticket)}</td>
        <td class="num">${fmtNumber(u.product_views)}</td>
        <td class="num">${u.conversion_pct}%</td>
        <td class="num">${fmtCurrency(u.wallet_balance)}</td>
        <td>${escapeHtml(u.last_activity)}</td>
      </tr>
    `
      )
      .join("");

    const filteredSpend = users.reduce((sum, u) => sum + u.total_spent, 0);
    const filteredOrders = users.reduce((sum, u) => sum + u.orders, 0);
    footer.innerHTML = `
      <span>Showing <strong>${users.length}</strong> of ${state.snapshot.users.length} synthetic shoppers</span>
      <span>Cohort orders: <strong>${fmtNumber(filteredOrders)}</strong> &middot; Cohort spend: <strong>${fmtCurrency(filteredSpend)}</strong></span>
    `;
  }

  function bindEvents() {
    document.getElementById("productSearch").addEventListener("input", (e) => {
      state.productQuery = e.target.value;
      renderProducts();
    });

    document.getElementById("productSort").addEventListener("change", (e) => {
      state.productSort = e.target.value;
      renderProducts();
    });

    document.getElementById("userSearch").addEventListener("input", (e) => {
      state.userQuery = e.target.value;
      renderUserTable();
    });

    document.querySelectorAll("#userTable .sort-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.dataset.sort;
        if (state.userSortKey === key) {
          state.userSortDir = state.userSortDir === "desc" ? "asc" : "desc";
        } else {
          state.userSortKey = key;
          state.userSortDir = key === "name" || key === "segment" ? "asc" : "desc";
        }
        document.querySelectorAll("#userTable .sort-btn").forEach((b) => {
          b.classList.remove("active", "asc", "desc");
        });
        btn.classList.add("active", state.userSortDir);
        renderUserTable();
      });
    });

    document.getElementById("exportProductsCsv").addEventListener("click", () => {
      downloadCsv(
        "axion_top_products.csv",
        [
          { key: "product_id", label: "product_id" },
          { key: "name", label: "name" },
          { key: "category", label: "category" },
          { key: "subcategory", label: "subcategory" },
          { key: "price", label: "price" },
          { key: "stock", label: "stock" },
          { key: "views", label: "views" },
          { key: "cart_adds", label: "cart_adds" },
          { key: "units_sold", label: "units_sold" },
          { key: "revenue", label: "revenue" },
          { key: "conversion_pct", label: "conversion_pct" },
        ],
        getFilteredProducts()
      );
    });

    document.getElementById("exportCategoriesCsv").addEventListener("click", () => {
      downloadCsv(
        "axion_category_metrics.csv",
        [
          { key: "category_id", label: "category_id" },
          { key: "category", label: "category" },
          { key: "active_products", label: "active_products" },
          { key: "views", label: "views" },
          { key: "cart_adds", label: "cart_adds" },
          { key: "orders", label: "orders" },
          { key: "units_sold", label: "units_sold" },
          { key: "revenue", label: "revenue" },
          { key: "revenue_share_pct", label: "revenue_share_pct" },
          { key: "conversion_pct", label: "conversion_pct" },
          { key: "abandoned_value", label: "abandoned_value" },
        ],
        state.snapshot.categories
      );
    });

    document.getElementById("exportUsersCsv").addEventListener("click", () => {
      downloadCsv(
        "axion_user_activity.csv",
        [
          { key: "user_id", label: "user_id" },
          { key: "name", label: "name" },
          { key: "email", label: "email" },
          { key: "segment", label: "segment" },
          { key: "orders", label: "orders" },
          { key: "total_spent", label: "total_spent" },
          { key: "avg_ticket", label: "avg_ticket" },
          { key: "product_views", label: "product_views" },
          { key: "conversion_pct", label: "conversion_pct" },
          { key: "wallet_balance", label: "wallet_balance" },
          { key: "last_activity", label: "last_activity" },
        ],
        getFilteredUsers()
      );
    });
  }

  function renderInteractiveViews() {
    renderKpis();
    renderCategoryPills();
    renderCategoryBars();
    renderProducts();
  }

  async function bootstrap() {
    initTheme();
    try {
      const resp = await fetch("data/analytics_snapshot.json");
      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status}`);
      }
      state.snapshot = await resp.json();
      const meta = state.snapshot.metadata || {};
      const notice = document.getElementById("datasetNotice");
      if (notice && meta.dataset_notice) {
        notice.textContent = meta.dataset_notice;
      }
      const footerMeta = document.getElementById("snapshotMeta");
      if (footerMeta) {
        footerMeta.textContent = `Snapshot generated ${meta.generated_at || ""} from ${meta.database_engine || "sqlite"} engine`;
      }
      renderInteractiveViews();
      renderTrendChart();
      renderSegmentPills();
      renderUserTable();
      bindEvents();
    } catch (err) {
      document.getElementById("kpiGrid").innerHTML =
        `<div class="card empty-state">Unable to load analytics snapshot (${escapeHtml(err.message)}).</div>`;
    }
  }

  document.addEventListener("DOMContentLoaded", bootstrap);
})();
