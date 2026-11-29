// Visual QA regressions: the top bar fits the window on the board (1440 wide) and the brief (phone width),
// and a toast fits a phone screen. Runs after the brief tests, so the brief page has its full top bar.
import { expect, test, type Page } from "@playwright/test";
import { briefProject, login, openBoard } from "./helpers";

/** How far the top bar's content reaches past the right edge of the window, in pixels (0 when it fits). */
async function headerOverflow(page: Page) {
  return page.evaluate(() => {
    const h = document.querySelector("header");
    if (!h) return -1;
    const right = Math.max(...[...h.querySelectorAll("*")].map((e) => e.getBoundingClientRect().right));
    return Math.max(0, Math.ceil(right - window.innerWidth), h.scrollWidth - h.clientWidth);
  });
}

test("board top bar fits at 1440 wide", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await openBoard(page);
  expect(await headerOverflow(page)).toBe(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(1440);
});

test("brief top bar fits at phone width", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await login(page);
  await page.goto(`/p/${briefProject()}/brief`);
  await page.locator("header").waitFor();
  await page.locator("[data-brief-status], [data-no-brief]").first().waitFor();
  expect(await headerOverflow(page)).toBe(0);
});

test("toasts fit a phone screen", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await openBoard(page);
  const box = await page.locator("div.fixed.bottom-4.right-4").first().boundingBox();
  expect(box).not.toBeNull();
  expect(box!.x).toBeGreaterThanOrEqual(0);
  expect(box!.width).toBeLessThanOrEqual(390 - 32);
});
