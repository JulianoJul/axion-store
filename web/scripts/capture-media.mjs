import { execFileSync, spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { chromium } from "@playwright/test";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const webRoot = path.resolve(__dirname, "..");
const repoRoot = path.resolve(webRoot, "..");
const mediaDir = path.join(repoRoot, "docs", "media");
const framesDir = fs.mkdtempSync(path.join(os.tmpdir(), "axion-frames-"));
const dbDir = fs.mkdtempSync(path.join(os.tmpdir(), "axion-media-db-"));
const dbPath = path.join(dbDir, "media.db");
const port = 8009;
const baseUrl = `http://127.0.0.1:${port}`;

async function waitForHealth(url, timeoutMs = 15000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const resp = await fetch(`${url}/health`);
      if (resp.ok) return;
    } catch {
      await new Promise((r) => setTimeout(r, 250));
    }
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error(`FastAPI server did not respond at ${url}/health within ${timeoutMs}ms`);
}

function runFfmpegGif(framePaths, outGif) {
  const listFile = path.join(framesDir, "frames.txt");
  const lines = [];
  for (let i = 0; i < framePaths.length; i += 1) {
    lines.push(`file '${framePaths[i]}'`);
    lines.push(`duration ${i === framePaths.length - 1 ? 1.8 : 1.1}`);
  }
  lines.push(`file '${framePaths[framePaths.length - 1]}'`);
  fs.writeFileSync(listFile, lines.join("\n") + "\n", "utf-8");

  const palette = path.join(framesDir, "palette.png");
  execFileSync(
    "ffmpeg",
    ["-y", "-f", "concat", "-safe", "0", "-i", listFile, "-vf", "fps=10,scale=1024:-1:flags=lanczos,palettegen", palette],
    { stdio: "inherit" }
  );
  execFileSync(
    "ffmpeg",
    [
      "-y",
      "-f",
      "concat",
      "-safe",
      "0",
      "-i",
      listFile,
      "-i",
      palette,
      "-lavfi",
      "fps=10,scale=1024:-1:flags=lanczos[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=3",
      outGif
    ],
    { stdio: "inherit" }
  );
}

async function main() {
  fs.mkdirSync(mediaDir, { recursive: true });

  execFileSync("uv", ["run", "axion", "seed", "--reset", "--db", dbPath, "--sample-dir", path.join(dbDir, "samples")], {
    cwd: repoRoot,
    stdio: "inherit"
  });

  const env = {
    ...process.env,
    AXION_DB_PATH: dbPath,
    AXION_EXPORT_DIR: path.join(dbDir, "reports"),
    AXION_SAMPLE_DIR: path.join(dbDir, "samples"),
    AXION_WEB_DIST: path.join(webRoot, "dist"),
    AUTO_SEED_DEMO: "1"
  };

  const server = spawn("uv", ["run", "axion", "serve", "--host", "127.0.0.1", "--port", String(port)], {
    cwd: repoRoot,
    env,
    stdio: "pipe"
  });

  let browser;
  try {
    await waitForHealth(baseUrl);
    browser = await chromium.launch({ headless: true });
    const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 });
    const page = await context.newPage();

    await page.goto(baseUrl, { waitUntil: "networkidle" });
    await page.waitForSelector("#appContent:not([hidden])");
    await page.waitForTimeout(300);

    const frame1 = path.join(framesDir, "01-overview-light.png");
    await page.screenshot({ path: path.join(mediaDir, "overview-light.png") });
    await page.screenshot({ path: frame1 });

    await page.locator("#trends").scrollIntoViewIfNeeded();
    await page.locator('[data-metric="orders"]').click();
    await page.waitForTimeout(250);
    const frame2 = path.join(framesDir, "02-trends-orders.png");
    await page.screenshot({ path: frame2 });

    await page.locator("#catalog").scrollIntoViewIfNeeded();
    await page.locator("#categoryFilter").selectOption("gpus");
    await page.waitForTimeout(250);
    const frame3 = path.join(framesDir, "03-catalog-gpus.png");
    await page.screenshot({ path: frame3 });

    await page.locator("#pipeline").scrollIntoViewIfNeeded();
    await page.locator("#loadSampleBtn").click();
    await page.locator("#runCleanBtn").click();
    await page.waitForSelector("#cleanResults:not([hidden])");
    await page.waitForTimeout(300);

    const frame4 = path.join(framesDir, "04-pipeline-workbench.png");
    await page.screenshot({ path: path.join(mediaDir, "pipeline-workbench.png") });
    await page.screenshot({ path: frame4 });

    await page.evaluate(() => window.scrollTo(0, 0));
    await page.locator("#themeToggle").click();
    await page.waitForTimeout(300);
    const frame5 = path.join(framesDir, "05-dark-mode.png");
    await page.screenshot({ path: path.join(mediaDir, "dark-mode.png") });
    await page.screenshot({ path: frame5 });

    runFfmpegGif([frame1, frame2, frame3, frame4, frame5], path.join(mediaDir, "workbench-flow.gif"));
    console.log(`Captured media assets in ${mediaDir}`);
  } finally {
    if (browser) await browser.close();
    server.kill("SIGTERM");
    fs.rmSync(framesDir, { recursive: true, force: true });
    fs.rmSync(dbDir, { recursive: true, force: true });
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
