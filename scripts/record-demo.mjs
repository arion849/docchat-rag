/**
 * Records the README demo video + screenshot against the live DocChat deploy.
 *
 * Playwright is intentionally not a project dependency — install it ad hoc:
 *
 *   mkdir -p /tmp/docchat-demo && cd /tmp/docchat-demo
 *   npm init -y && npm i playwright && npx playwright install chromium
 *   node /path/to/DocChat/scripts/record-demo.mjs
 *
 * Outputs ./out/demo.webm and ./out/screenshot.png in the cwd. Convert with:
 *
 *   ffmpeg -i out/demo.webm -vf "fps=10,scale=960:-1:flags=lanczos,palettegen" /tmp/palette.png
 *   ffmpeg -i out/demo.webm -i /tmp/palette.png \
 *     -lavfi "fps=10,scale=960:-1:flags=lanczos[x];[x][1:v]paletteuse" docs/demo.gif
 */
import { createRequire } from "node:module";
import { mkdirSync, readdirSync, renameSync } from "node:fs";
import { join } from "node:path";

// Resolve playwright from the *cwd* (the ad-hoc install dir), not this file.
const require = createRequire(join(process.cwd(), "_resolve_from_cwd.js"));
const { chromium } = require("playwright");

const APP_URL = process.env.DEMO_URL ?? "https://doc-chat-msyj.vercel.app";
const OUT = join(process.cwd(), "out");
const SIZE = { width: 1280, height: 800 };
const QUESTION = "What is the late fee?";

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** Wait until the newest answer bubble's text stops growing (stream done). */
async function waitForStreamEnd(page, timeoutMs = 90_000) {
  const answers = page.locator("p.whitespace-pre-wrap");
  const deadline = Date.now() + timeoutMs;
  let previous = "";
  while (Date.now() < deadline) {
    await sleep(900);
    const text = await answers.last().innerText().catch(() => "");
    if (text && text === previous) return;
    previous = text;
  }
  throw new Error("answer never stabilized — stream did not finish?");
}

async function main() {
  mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({
    viewport: SIZE,
    recordVideo: { dir: join(OUT, "video"), size: SIZE },
  });
  const page = await context.newPage();

  console.log("→ landing");
  await page.goto(APP_URL, { waitUntil: "networkidle" });
  await sleep(2000);

  console.log("→ sample lease");
  await page.getByText("Try a sample lease").click();
  await page.getByText("passages ready").waitFor({ timeout: 30_000 });
  await sleep(1200);

  console.log("→ question");
  const input = page.getByPlaceholder(/Ask your document/);
  await input.pressSequentially(QUESTION, { delay: 55 });
  await sleep(400);
  await input.press("Enter");
  await waitForStreamEnd(page);
  await sleep(1800); // let the cited-only panel sink in

  console.log("→ click inline citation");
  await page.locator('[title^="Show passage"]').first().click();
  await sleep(2000);

  console.log("→ screenshot");
  await page.screenshot({ path: join(OUT, "screenshot.png") });

  console.log("→ summary");
  await page.getByRole("button", { name: "Summarize this document" }).click();
  await waitForStreamEnd(page);
  await sleep(2500); // hold the final frame

  await context.close(); // flushes the video file
  await browser.close();

  const webm = readdirSync(join(OUT, "video")).find((f) => f.endsWith(".webm"));
  renameSync(join(OUT, "video", webm), join(OUT, "demo.webm"));
  console.log(`✓ ${join(OUT, "demo.webm")} + screenshot.png`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
