// Storage: the dashboard says when projects are only on this Mac and Google Drive is set up; Settings moves them
// into My Drive after showing the plan, and frees the space of a released film. Google Drive here is a fake folder
// (serve.sh), so files cannot really become online-only: release reports them as still on this Mac, which is what
// it does for files Drive has not finished uploading. Runs last: it moves every e2e project.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import { expect, test } from "@playwright/test";
import { E2E, login } from "./helpers";

test.describe.configure({ mode: "serial" });
const DRIVE = `${E2E}/CloudStorage/GoogleDrive-e2e@example.com/My Drive`;
const id = (name: string) => fs.readFileSync(`${E2E}/project-${name}`, "utf8").trim();
const folderOf = (pid: string) =>
  execFileSync("sqlite3", [`${E2E}/home/motionboard.db`, `SELECT folder FROM project WHERE id = '${pid}';`]).toString().trim();

test("projects only on this Mac: the dashboard says so once, and Settings shows where they are", async ({ page }) => {
  await login(page);
  await page.goto("/");
  const notice = page.locator("[data-storage-notice]");
  await expect(notice).toContainText("Your projects are only on this Mac.");
  await expect(notice).toContainText("e2e@example.com");
  await notice.getByRole("link", { name: "Review in Settings" }).click();
  await page.waitForURL(/\/settings#storage$/);
  const s = page.locator("[data-storage]");
  await expect(s.locator("[data-projects-root]")).toHaveText(`${E2E}/projects`);
  await expect(s.locator("[data-storage-where]")).toHaveAttribute("data-storage-where", "local");
  await expect(s.locator("[data-drive]")).toHaveText("e2e@example.com");
  await expect(s.locator("[data-storage-suggest]")).toContainText(`${DRIVE}/Motionboard/projects`);
  await expect(s.locator(`[data-storage-project='${id("done")}']`)).toContainText("needs Google Drive");
});

test("moving into Google Drive shows the plan first, then copies, checks and keeps the originals", async ({ page }) => {
  const before = folderOf(id("review"));
  await login(page);
  await page.goto("/settings");
  const s = page.locator("[data-storage]");
  await s.getByRole("button", { name: "Review the move" }).click();
  const plan = s.locator("[data-move-plan]");
  await expect(plan).toContainText(`${DRIVE}/Motionboard/projects`);
  await expect(plan).toContainText("E2E Review: copied and checked");
  expect(fs.existsSync(`${DRIVE}/Motionboard`)).toBe(false); // the plan moved nothing

  await plan.getByRole("button", { name: "Move to Google Drive" }).click();
  await expect(s.locator("[data-storage-done]")).toContainText("Google Drive is uploading them now", { timeout: 60_000 });
  await expect(s.locator("[data-storage-where]")).toHaveAttribute("data-storage-where", "my_drive");
  const after = folderOf(id("review"));
  expect(after.startsWith(`${DRIVE}/Motionboard/projects/`)).toBe(true);
  expect(fs.readdirSync(`${after}/plates`).sort()).toEqual(fs.readdirSync(`${before}/plates`).sort());
  expect(fs.existsSync(before)).toBe(true); // the original stays where it was
  expect(JSON.parse(fs.readFileSync(`${E2E}/config.json`, "utf8")).projects_root).toBe(`${DRIVE}/Motionboard/projects`);

  // the films still show their plates, now read from Drive, and the notice is gone
  await page.goto("/");
  await expect(page.locator(`[data-production='${id("review")}'] img`)).toBeVisible();
  await expect(page.locator(`[data-production='${id("review")}'] [data-media-missing]`)).toHaveCount(0);
  await expect(page.locator("[data-storage-plan], [data-storage-notice]")).toHaveCount(0);
});

test("a released film can free its space; one still in production cannot", async ({ page }) => {
  await login(page);
  await page.goto("/settings");
  const s = page.locator("[data-storage]");
  await expect(s.locator(`[data-storage-project='${id("review")}']`)).toContainText("after release");
  const done = s.locator(`[data-storage-project='${id("done")}']`);
  await expect(done).toContainText("Google Drive");
  await done.locator(`[data-free='${id("done")}']`).click();
  await expect(done).toContainText("Files stay in Drive.");
  await done.getByRole("button", { name: "Free up space" }).click();
  // a fake Drive cannot take files online-only, so every file is reported as still on this Mac; nothing is deleted
  await expect(s.locator("[data-storage-done]")).toContainText("Every file is still in Google Drive");
  await expect(s.locator("[data-storage-done]")).toContainText("still uploading and stayed on this Mac");
  expect(fs.readdirSync(`${folderOf(id("done"))}/plates`).length).toBeGreaterThan(0);
});
