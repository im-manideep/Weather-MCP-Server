// Capture localhost screenshots with puppeteer-core + system Chrome.
// Auto-increments filenames; never overwrites.
import puppeteer from "puppeteer-core";
import { readdirSync, mkdirSync } from "node:fs";
import { join } from "node:path";

const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";
const URL = "http://localhost:3000";
const OUT_DIR = "temporary screenshots";
mkdirSync(OUT_DIR, { recursive: true });

function nextPath(suffix) {
  const existing = readdirSync(OUT_DIR).filter((f) => f.startsWith("screenshot-"));
  let n = 1;
  while (existing.includes(`screenshot-${n}${suffix}.png`)) n++;
  return join(OUT_DIR, `screenshot-${n}${suffix}.png`);
}

const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: "new",
  args: ["--no-sandbox", "--hide-scrollbars"],
});

try {
  // Desktop
  const page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 900, deviceScaleFactor: 2 });
  await page.goto(URL, { waitUntil: "networkidle0" });
  await new Promise((r) => setTimeout(r, 1200)); // let entrance anims settle
  const desktopPath = nextPath("-desktop");
  await page.screenshot({ path: desktopPath });
  console.log("saved", desktopPath);

  // Mobile
  const m = await browser.newPage();
  await m.setViewport({ width: 390, height: 844, deviceScaleFactor: 2 });
  await m.goto(URL, { waitUntil: "networkidle0" });
  await new Promise((r) => setTimeout(r, 1200));
  const mobilePath = nextPath("-mobile");
  await m.screenshot({ path: mobilePath });
  console.log("saved", mobilePath);
} finally {
  await browser.close();
}
