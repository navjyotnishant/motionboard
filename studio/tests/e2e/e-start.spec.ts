// T028, T054: the start screen offers the creative brief first, then a template, then Quick Start. Quick Start
// makes no model call before consent, shows what it would send, and then goes through the restricted helper.
// The template path drafts a board exactly as before.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { claudeCalls, claudeMode, E2E, ENGINE, login, RESTRICTIONS } from "./helpers";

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
  // "never sent" promises only media; path filtering and typed credentials are disclosed apart from it
  await expect(quick.locator("[data-manifest] [data-never] li")).toHaveText(["Song audio, any audio file",
    "Reference images, plates, clips, any media file"]);
  await expect(quick.locator("[data-manifest] [data-never]")).not.toContainText(/key|token|path/i);
  await expect(quick.locator("[data-manifest] [data-filtered]")).toContainText("wherever they can be recognised");
  await expect(quick.locator("[data-manifest] [data-filtered]")).toContainText("Windows drive and network paths");
  await expect(quick.locator("[data-manifest] [data-limits]")).toContainText("not a guarantee");
  await expect(quick.locator("[data-manifest] [data-limits]")).toContainText("may be sent as written");
  await expect(quick.locator("[data-manifest] [data-caution]")).toContainText("does not look for passwords, API keys or tokens");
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

// Post-merge review, issue 3: Quick Start fails safely. A short or malformed answer, a failed save and a failed
// selection each stop with the reason shown, no concept cards and no board. The two engine failures are forced with
// a temporary trigger in the throwaway database, removed afterwards.
test("Quick Start: an incomplete answer, a failed save and a failed selection show the error and draft nothing", async ({ page }) => {
  const db = `${E2E}/home/motionboard.db`;
  const sql = (q: string) => execFileSync("sqlite3", [db, q]).toString().trim();
  claudeMode("ok");
  await login(page);
  await page.goto("/new");
  await page.getByPlaceholder("Paper Boats", { exact: true }).fill("Quick Fails Safely");
  await page.getByRole("button", { name: "Give a path on this Mac instead" }).click();
  await page.getByPlaceholder("/Users/you/Music/song.wav").fill(`${ENGINE}/tests/fixtures/song10s.wav`);
  await page.getByRole("button", { name: "Create and analyse" }).click();
  await expect(page.getByText("How do you want to start?")).toBeVisible({ timeout: 60_000 });
  const { projects } = await (await page.request.get("/api/projects")).json();
  const pid = projects.find((p: { title: string }) => p.title === "Quick Fails Safely").id as string;
  const folder = sql(`SELECT folder FROM project WHERE id = '${pid}';`);
  const saved = () => Number(sql(`SELECT count(*) FROM concept WHERE project_id = '${pid}';`));
  const shotLists = () => { const d = path.join(folder, "concepts"); return fs.existsSync(d) ? fs.readdirSync(d).filter((f) => f.startsWith("shots-")) : []; };

  const quick = page.locator("[data-quick-start]");
  await quick.getByRole("button", { name: "Allow for this project" }).click();
  const go = quick.getByRole("button", { name: /three (new )?concepts/i });
  const error = quick.locator("[data-quick-error]");
  const cards = quick.locator("[data-concept]");

  try {
    // one concept, asked twice: refused, nothing saved
    claudeMode("one");
    let before = claudeCalls().length;
    await go.click();
    await expect(error).toContainText("the answer has 1 concept, not 3", { timeout: 30_000 });
    await expect(cards).toHaveCount(0);
    expect(claudeCalls().length - before).toBe(2); // the one retry, then the refusal
    expect(saved()).toBe(0);

    // prose instead of JSON: refused the same way
    claudeMode("garbage");
    before = claudeCalls().length;
    await go.click();
    await expect(error).toContainText("Claude's answer was not usable", { timeout: 30_000 });
    await expect(cards).toHaveCount(0);
    expect(saved()).toBe(0);

    // a usable answer the engine cannot save: the error, no cards, no shot lists
    claudeMode("ok");
    sql("CREATE TRIGGER e2e_no_concepts BEFORE INSERT ON concept BEGIN SELECT RAISE(ABORT, 'e2e: concepts cannot be saved'); END;");
    await go.click();
    await expect(error).toContainText("The concepts could not be saved", { timeout: 30_000 });
    await expect(error).toContainText("e2e: concepts cannot be saved");
    await expect(cards).toHaveCount(0);
    expect(saved()).toBe(0);
    expect(shotLists()).toEqual([]);
    sql("DROP TRIGGER e2e_no_concepts;");

    // saved: three cards, each a real row with its shot list
    await go.click();
    await expect(cards).toHaveCount(3, { timeout: 30_000 });
    await expect(error).toHaveCount(0);
    expect(saved()).toBe(3);
    expect(shotLists()).toHaveLength(3);

    // selecting fails: the reason is shown, nothing is drafted, the page stays
    sql("CREATE TRIGGER e2e_no_choice BEFORE UPDATE ON concept BEGIN SELECT RAISE(ABORT, 'e2e: selection failed'); END;");
    await cards.first().getByRole("button", { name: "Use this concept" }).click();
    await expect(page.locator("[data-start-error]")).toContainText("The concept could not be selected, so no board was drafted");
    await expect(page.locator("[data-start-error]")).toContainText("e2e: selection failed");
    await expect(page.locator("[data-start-error]")).toBeInViewport(); // beside the card that was used, not off screen
    await expect(page).toHaveURL(/\/new$/);
    expect(Number(sql(`SELECT count(*) FROM shot WHERE project_id = '${pid}';`))).toBe(0);
    expect(sql(`SELECT coalesce(concept_id, '') FROM project WHERE id = '${pid}';`)).toBe("");
    sql("DROP TRIGGER e2e_no_choice;");

    // once the cause is gone the same card works
    await cards.first().getByRole("button", { name: "Use this concept" }).click();
    await page.waitForURL(new RegExp(`/p/${pid}`), { timeout: 30_000 });
    await expect(page.locator("[data-shot='1']")).toBeVisible();
  } finally {
    claudeMode("ok");
    sql("DROP TRIGGER IF EXISTS e2e_no_concepts; DROP TRIGGER IF EXISTS e2e_no_choice;");
  }
});
