import { expect, test } from "@playwright/test";

test.describe("Axion Store Workbench (static snapshot runtime)", () => {
  test("loads KPIs cleanly with zero console errors or broken images", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (err) => errors.push(err.message));
    page.on("console", (msg) => {
      if (msg.type() === "error") {
        const text = msg.text();
        const url = msg.location().url;
        if (!url.includes("/api/v1/snapshot") && !text.includes("/api/v1/snapshot")) {
          errors.push(text);
        }
      }
    });

    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto("/");

    await expect(page.locator("#appContent")).toBeVisible();
    await expect(page.locator("#runtimeBadge")).toHaveText("Static snapshot");
    await expect(page.locator("#kpiRevenue")).not.toHaveText("$0.00");
    await expect(page.locator("#kpiOrders")).not.toHaveText("0");
    await expect(page.locator("#catalogBody tr")).toHaveCount(14);
    await expect(page.locator("#commitIngestBtn")).toBeHidden();

    const brokenImages = await page.evaluate(async () => {
      const imgs = Array.from(document.querySelectorAll("img"));
      for (const img of imgs) {
        img.loading = "eager";
        if (!img.complete) {
          await new Promise<void>((resolve) => {
            img.addEventListener("load", () => resolve(), { once: true });
            img.addEventListener("error", () => resolve(), { once: true });
          });
        }
      }
      return imgs.filter((img) => img.naturalWidth === 0).map((img) => img.src);
    });
    expect(brokenImages).toEqual([]);
    expect(errors).toEqual([]);
  });

  test("persists theme and language toggles across reload", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("#appContent")).toBeVisible();

    await page.locator("#themeToggle").click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");

    await page.locator("#langToggle").click();
    await expect(page.locator("html")).toHaveAttribute("lang", "es");
    await expect(page.locator("#runtimeBadge")).toHaveText("Snapshot estático");

    await page.reload();
    await expect(page.locator("#appContent")).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await expect(page.locator("html")).toHaveAttribute("lang", "es");
    await expect(page.locator("#themeToggle")).toHaveText("Tema claro");

    await page.locator("#langToggle").click();
    await page.locator("#themeToggle").click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
  });

  test("supports SVG chart metric toggles and keyboard readout", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("#appContent")).toBeVisible();

    const readout = page.locator("#chartReadout");
    await page.locator('[data-metric="orders"]').click();
    await expect(page.locator('[data-metric="orders"]')).toHaveAttribute("aria-pressed", "true");
    await expect(readout).toContainText("Peak");

    const firstBar = page.locator("#trendChart rect.chart-bar").first();
    await firstBar.focus();
    const label = await firstBar.getAttribute("aria-label");
    expect(label).toBeTruthy();
    await firstBar.press("Enter");
    await expect(readout).toHaveText(label ?? "");

    const thirdBar = page.locator("#trendChart rect.chart-bar").nth(2);
    await thirdBar.focus();
    const thirdLabel = await thirdBar.getAttribute("aria-label");
    await thirdBar.press("Space");
    await expect(readout).toHaveText(thirdLabel ?? "");
  });

  test("filters catalog, shows empty state, sorts, and restores dialog focus", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("#appContent")).toBeVisible();

    await page.locator("#categoryFilter").selectOption("gpus");
    await expect(page.locator("#catalogBody tr")).toHaveCount(3);

    await page.locator("#searchInput").fill("NONEXISTENT_SKU_999");
    await expect(page.locator("#catalogEmpty")).toBeVisible();
    await expect(page.locator("#catalogTableWrap")).toBeHidden();

    await page.locator("#emptyResetBtn").click();
    await expect(page.locator("#catalogBody tr")).toHaveCount(14);

    await page.locator("#sortSelect").selectOption("name_asc");
    const firstRowText = await page.locator("#catalogBody tr").first().innerText();
    expect(firstRowText.length).toBeGreaterThan(0);

    const inspectBtn = page.locator("#catalogBody tr button").first();
    await inspectBtn.click();
    await expect(page.locator("#productDialog")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.locator("#productDialog")).toBeHidden();
    await expect(inspectBtn).toBeFocused();
  });

  test("switches customer RFM cohort tabs", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("#appContent")).toBeVisible();

    await page.locator('[data-segment="vip"]').click();
    await expect(page.locator('[data-segment="vip"]')).toHaveAttribute("aria-pressed", "true");
    const vipRows = await page.locator("#customersBody tr").count();
    expect(vipRows).toBeGreaterThan(0);
    const segTexts = await page.locator("#customersBody tr td:nth-child(3)").allInnerTexts();
    expect(segTexts.every((text) => text.trim() === "VIP")).toBe(true);
  });

  test("cleans messy sample CSV (12/6/2/4) and triggers CSV downloads", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("#appContent")).toBeVisible();

    await page.locator("#loadSampleBtn").click();
    await page.locator("#runCleanBtn").click();

    await expect(page.locator("#cleanResults")).toBeVisible();
    await expect(page.locator("#statRead")).toHaveText("12");
    await expect(page.locator("#statAccepted")).toHaveText("6");
    await expect(page.locator("#statDedup")).toHaveText("2");
    await expect(page.locator("#statRejected")).toHaveText("4");
    await expect(page.locator("#commitIngestBtn")).toBeHidden();

    const [cleanedDl] = await Promise.all([
      page.waitForEvent("download"),
      page.locator("#downloadCleanedBtn").click()
    ]);
    expect(cleanedDl.suggestedFilename()).toBe("axion_cleaned_orders.csv");

    const [quarantineDl] = await Promise.all([
      page.waitForEvent("download"),
      page.locator("#downloadQuarantineBtn").click()
    ]);
    expect(quarantineDl.suggestedFilename()).toBe("axion_quarantined_rows.csv");
  });

  test("maintains zero horizontal overflow and unclipped chart labels across tablet and mobile", async ({ page }) => {
    for (const vp of [
      { width: 768, height: 1024 },
      { width: 375, height: 812 }
    ]) {
      await page.setViewportSize(vp);
      await page.goto("/");
      await expect(page.locator("#appContent")).toBeVisible();

      const metrics = await page.evaluate(() => {
        const overflow = document.documentElement.scrollWidth > document.documentElement.clientWidth;
        const svg = document.querySelector("#trendChart svg");
        const labels = Array.from(document.querySelectorAll("#trendChart .chart-axis-label"));
        let clippedLabel = false;
        if (svg) {
          const svgRect = svg.getBoundingClientRect();
          clippedLabel = labels.some((el) => {
            const rect = el.getBoundingClientRect();
            return rect.right > svgRect.right + 2 || rect.left < svgRect.left - 2;
          });
        }
        return { overflow, clippedLabel, scrollW: document.documentElement.scrollWidth, clientW: document.documentElement.clientWidth };
      });

      expect(metrics.overflow, `overflow at ${vp.width}x${vp.height}: ${metrics.scrollW} > ${metrics.clientW}`).toBe(false);
      expect(metrics.clippedLabel, `clipped SVG axis label at ${vp.width}x${vp.height}`).toBe(false);
    }
  });
});
