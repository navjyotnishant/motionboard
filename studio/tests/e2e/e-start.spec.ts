// T028, T054: the start screen offers the creative brief first, then a template, then Quick Start. Quick Start
// makes no model call before consent, shows what it would send, and then goes through the restricted helper.
// The template path drafts a board exactly as before.
import { expect, test } from "@playwright/test";
import { claudeCalls, claudeMode, ENGINE, login, RESTRICTIONS } from "./helpers";

test("start: brief first, Quick Start under consent, template unchanged", async ({ page }) => {
  claudeMode("ok");
  await login(page);
  await page.goto("/new");
  await page.getByPlaceholder("Paper Boats", { exact: true }).fill("From the Studio");
  await page.getByRole("button", { name: "Give a path on this Mac instead" }).click();
  await page.getByPlaceholder("/Users/you/Music/song.wav").fill(`${ENGINE}/tests/fixtures/song10s.wav`);
  await page.locator("[data-more] summary").click();
  await page.locator("textarea[name='lyrics']").fill("paper boats on a silver river\nfolding wishes into the night");
  await page.getByRole("button", { name: "Create and analyse" }).click();
  await expect(page.getByText("How do you want to start?")).toBeVisible({ timeout: 60_000 });

  // order: Creative Brief, Template, Quick Start
  expect(await page.locator("[data-start]").evaluateAll((els) => els.map((e) => e.getAttribute("data-start"))))
    .toEqual(["brief", "template", "quick"]);
  await expect(page.getByRole("button", { name: "Start with a creative brief" })).toBeVisible();

  // Quick Start before consent: the question and the manifest, a disabled button, and no call
  const quick = page.locator("[data-quick-start]");
  const before = claudeCalls().length;
  await expect(quick.locator("[data-consent]")).toBeVisible();
  await expect(quick.locator("[data-manifest]")).toContainText("What is never sent");
  await expect(quick.locator("[data-manifest]")).toContainText("Lyrics text");
  const go = quick.getByRole("button", { name: "Brainstorm three concepts" });
  await expect(go).toBeDisabled();
  const { projects } = await (await page.request.get("/api/projects")).json();
  const id = projects.find((p: { title: string }) => p.title === "From the Studio").id;
  const refused = await page.request.post("/api/brainstorm", { data: { project_id: id, answers: {} },
    headers: { origin: "http://127.0.0.1:4399" } });
  expect(refused.status()).toBe(409);
  expect((await refused.json()).error).toBe("CONSENT_REQUIRED");
  expect(claudeCalls().length).toBe(before);

  // allow, then three concepts through the restricted helper
  await quick.getByRole("button", { name: "Allow for this project" }).click();
  await expect(quick.locator("[data-assist-bar]")).toBeVisible();
  await expect(go).toBeEnabled();
  await go.click();
  await expect(quick.getByText("Stub Rivers", { exact: true })).toBeVisible({ timeout: 30_000 });
  await expect(quick.getByText("Stub Letters", { exact: true })).toBeVisible();
  await expect(quick.getByText("Stub Rooms", { exact: true })).toBeVisible();
  const made = claudeCalls().slice(before);
  expect(made).toHaveLength(1);
  expect(made[0].kind).toBe("quick_start");
  expect(made[0].args).toEqual(RESTRICTIONS);
  expect(made[0].holds).toEqual([]);
  expect(made[0].token).toBeNull();

  // the template path is what it was
  await page.getByRole("button", { name: /Mood Loop/ }).click();
  await page.getByRole("button", { name: "Cosmic" }).click();
  await page.getByRole("button", { name: "Draft the board" }).click();
  await page.waitForURL(/\/p\//, { timeout: 30_000 });
  await expect(page.locator("[data-shot='1']")).toBeVisible();
});
