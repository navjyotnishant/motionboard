// Feature 005: the Production Dashboard and the Project Overview, against three seeded films (serve.sh):
// "E2E Review" has four plates waiting, "E2E Failed" has a failed render on shot 3, "E2E Done" is completed.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import { expect, test, type Page } from "@playwright/test";
import { E2E, login, mbChat } from "./helpers";

test.describe.configure({ mode: "serial" });
const id = (name: "review" | "failed" | "done") => fs.readFileSync(`${E2E}/project-${name}`, "utf8").trim();
const card = (page: Page, pid: string) => page.locator(`[data-production='${pid}']`);
const stage = (page: Page, pid: string, name: string) => card(page, pid).locator(`[data-stage='${name}']`);
type Prod = { id: string; title: string; status: string; count: number; next: { label: string; href: string } | null;
  attention: { kind: string; severity: string; href: string; action: string }[]; resume: { label: string; href: string } };
const api = async (page: Page) => (await (await page.request.get("/api/projects")).json()).projects as Prod[];

async function home(page: Page) {
  await login(page);
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Production Dashboard" })).toBeVisible();
  await expect(page.locator("[data-production]").first()).toBeVisible();
}

test("the home shows each film's real state, count and next action", async ({ page }) => {
  await home(page);
  await expect(page.getByText("Your films, their progress and what needs your attention.")).toBeVisible();
  await expect(page.getByRole("link", { name: "New Project" })).toHaveAttribute("href", "/new");

  const review = card(page, id("review"));
  await expect(review.locator("[data-status]")).toHaveAttribute("data-status", "needs_review");
  await expect(stage(page, id("review"), "storyboard")).toHaveAttribute("data-state", "complete");
  await expect(stage(page, id("review"), "plates")).toHaveAttribute("data-state", "waiting");
  await expect(stage(page, id("review"), "clips")).toHaveAttribute("data-state", "not_started");
  await expect(stage(page, id("review"), "art")).toHaveAttribute("data-state", "not_used");
  await expect(stage(page, id("review"), "brief")).toHaveAttribute("data-state", "not_used"); // it went on without a brief
  await expect(review.locator("[data-attention-count]")).toHaveAttribute("data-attention-count", "1");
  await expect(review.locator("[data-attention-count]")).toContainText("4 plates to review");
  await expect(review.locator("[data-next]")).toHaveText("Next: Review plates");
  await expect(review.locator("[data-resume]")).toHaveText("Resume Production");
  await expect(review.locator("img")).toBeVisible(); // its first plate is its artwork

  const failed = card(page, id("failed"));
  await expect(failed.locator("[data-status]")).toHaveAttribute("data-status", "blocked");
  await expect(stage(page, id("failed"), "plates")).toHaveAttribute("data-state", "complete");
  await expect(stage(page, id("failed"), "clips")).toHaveAttribute("data-state", "blocked");
  await expect(failed.locator("[data-next]")).toHaveText("Next: Rerun shot 3");
  await expect(failed.locator("[data-attention-count]")).toContainText("2 items need attention"); // the failure, and three clips to review

  const done = card(page, id("done"));
  await expect(done.locator("[data-status]")).toHaveAttribute("data-status", "completed");
  for (const s of ["storyboard", "plates", "clips", "final"]) await expect(stage(page, id("done"), s)).toHaveAttribute("data-state", "complete");
  await expect(stage(page, id("done"), "art")).toHaveAttribute("data-state", "not_used"); // never drawn as complete
  await expect(done.locator("[data-attention-count]")).toHaveCount(0); // no zero counter
  await expect(done.locator("[data-next]")).toHaveCount(0);
  await expect(done.locator("[data-resume]")).toHaveText("Open Project");
  await expect(done).toContainText("Completed");

  // nothing on the page is a percentage, and there is no On Hold
  await expect(page.locator("main")).not.toContainText("%");
  await expect(page.locator("[data-filter]")).toHaveCount(5);
  await expect(page.getByText("On Hold")).toHaveCount(0);
});

test("the card and the Overview count the same things, from the same list", async ({ page }) => {
  await login(page);
  const list = await api(page);
  for (const name of ["review", "failed", "done"] as const) {
    const p = list.find((x) => x.id === id(name))!;
    const board = await (await page.request.get(`/api/projects/${p.id}`)).json();
    const over = board.overview.production as Prod;
    expect(over.count, name).toBe(p.count);
    expect(over.attention, name).toEqual(p.attention);
    expect(p.count, name).toBe(p.attention.filter((a) => a.severity !== "info").length * (p.status === "completed" ? 0 : 1));
    if (p.attention.length && p.status !== "completed") expect(p.next, name).toEqual({ label: p.attention[0].action, href: p.attention[0].href });
  }
  const failed = list.find((x) => x.id === id("failed"))!;
  expect(failed.attention.map((a) => `${a.severity}:${a.kind}`)).toEqual(["error:render_failed", "warning:clips_review"]);
});

test("filters and sorting work on real statuses", async ({ page }) => {
  await home(page);
  const list = await api(page);
  const n = (s: string) => list.filter((p) => p.status === s).length;
  await expect(page.locator("[data-filter='all']")).toContainText(String(list.length));
  await expect(page.locator("[data-filter='blocked']")).toContainText(String(n("blocked")));
  await page.locator("[data-filter='blocked']").click();
  await expect(page.locator("[data-filter='blocked']")).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("[data-production]")).toHaveCount(n("blocked"));
  await expect(card(page, id("failed"))).toBeVisible();
  await page.locator("[data-filter='completed']").click();
  await expect(page.locator("[data-production]")).toHaveCount(n("completed"));
  await expect(card(page, id("done"))).toBeVisible();
  await page.locator("[data-filter='all']").click();
  await page.locator("[data-sort]").selectOption("title");
  const titles = await page.locator("[data-production] h2").allTextContents();
  expect(titles).toEqual([...titles].sort((a, b) => a.localeCompare(b)));
});

test("Resume Production opens the step that needs the creator", async ({ page }) => {
  await home(page);
  // plates to review: Grid, first such shot selected, its panel open
  await card(page, id("review")).locator("[data-resume]").click();
  await page.waitForURL(new RegExp(`/p/${id("review")}\\?view=grid&shot=1`));
  await expect(page.locator("[data-shot='1']")).toBeVisible();
  await expect(page.locator("aside")).toContainText("Plate to review");
  await page.reload(); // a link, so a reload lands on the same place
  await expect(page.locator("aside")).toContainText("Plate to review");

  // a failed render: that shot, with its state
  await home(page);
  await card(page, id("failed")).locator("[data-resume]").click();
  await page.waitForURL(new RegExp(`/p/${id("failed")}\\?view=grid&shot=3`));
  await expect(page.locator("aside")).toContainText("Clip failed");

  // a completed film opens on its Overview
  await home(page);
  await card(page, id("done")).locator("[data-resume]").click();
  await page.waitForURL(new RegExp(`/p/${id("done")}\\?view=overview`));
  await expect(page.locator("[data-view-body='overview']")).toBeVisible();

  // a shot number that no longer exists selects nothing and breaks nothing
  await page.goto(`/p/${id("review")}?view=grid&shot=99`);
  await expect(page.locator("[data-shot='1']")).toBeVisible();
  await expect(page.locator("aside")).toHaveCount(0);
});

test("Overview is the first tab and the default; Grid, Story and Art are where they were", async ({ page }) => {
  await login(page);
  await page.goto(`/p/${id("failed")}`); // a fresh browser: nothing saved, nothing named
  await expect(page.locator("[data-view-body='overview']")).toBeVisible();
  expect(await page.locator("[data-view]").evaluateAll((els) => els.map((e) => e.textContent?.trim()))).toEqual(["Overview", "Grid", "Story", "Art"]);
  expect(await page.locator("[data-section]").evaluateAll((els) => els.map((e) => e.getAttribute("data-section")).sort()))
    .toEqual(["activity", "art", "attention", "foundation", "identity", "pipeline"]);

  // each section shows this film's state
  await expect(page.locator("[data-section='identity']")).toContainText("E2E Failed");
  await expect(page.locator("[data-section='identity'] [data-status]")).toHaveAttribute("data-status", "blocked");
  await expect(page.locator("[data-section='foundation'] [data-brief-state]")).toHaveAttribute("data-brief-state", "none");
  await expect(page.locator("[data-section='art'] [data-art-status]")).toHaveText("No art direction");
  await expect(page.locator("[data-section='pipeline'] [data-stage='clips']")).toHaveAttribute("data-state", "blocked");
  const items = page.locator("[data-section='attention'] [data-attention]");
  await expect(items).toHaveCount(2);
  await expect(items.first()).toHaveAttribute("data-severity", "error"); // failures first
  await expect(items.first()).toContainText("Render failed on shot 3");
  await expect(items.first()).toContainText("test fixture: the render did not finish"); // the stored reason, not an invented one
  await expect(page.locator("[data-section='attention'] [data-attention-count]")).toHaveAttribute("data-attention-count", "2");
  await expect(page.locator("[data-section='activity']")).toContainText("Plates approved");
  await expect(page.locator("[data-section='activity']")).toContainText("Clip render failed for shot 3");
  await expect(page.locator("[data-section='activity'] time").first()).toHaveAttribute("datetime", /^20\d\d-/);
  // the Overview holds no approving or destructive control of its own
  await expect(page.locator("[data-view-body='overview'] button")).toHaveCount(0);

  // shortcuts do not fire here
  await page.keyboard.press("q");
  await expect(page.getByText("Render queue")).toHaveCount(0);

  // an attention item and a pipeline stage open their existing workflows
  await items.first().click();
  await expect(page.locator("aside")).toContainText("Clip failed");
  await expect(page.locator("[data-shot='3']")).toBeVisible();
  await page.locator("[data-view='overview']").click();
  await page.locator("[data-section='pipeline'] [data-stage='storyboard']").click();
  await expect(page.locator("[data-view-body='overview']")).toHaveCount(0);
  await expect(page.locator("[data-shot='1']")).toBeVisible();
  await page.locator("[data-view='overview']").click();
  await page.locator("[data-section='pipeline'] [data-stage='art']").click();
  await expect(page.getByText(/art direction/i).first()).toBeVisible();

  // the three old views still work, and shortcuts are back
  await page.locator("[data-view='grid']").click();
  await expect(page.locator("[data-shot]")).toHaveCount(4);
  await page.keyboard.press("q");
  await expect(page.getByText("Render queue")).toBeVisible();
  await page.keyboard.press("q");
  await page.locator("[data-view='story']").click();
  await expect(page.locator("[data-shot='1']")).toBeVisible();

  // the view this browser last used still wins over the default; a view named in the link wins over both
  await page.goto(`/p/${id("done")}`);
  await expect(page.locator("[data-shot='1']")).toBeVisible();
  await expect(page.locator("[data-view-body='overview']")).toHaveCount(0);
  await page.goto(`/p/${id("done")}?view=overview`);
  await expect(page.locator("[data-view-body='overview']")).toBeVisible();
  await expect(page.locator("[data-section='attention'] [data-attention-empty]")).toBeVisible();
  await expect(page.locator("[data-section='pipeline'] [data-stage='final']")).toHaveAttribute("data-state", "complete");
});

test("a change made from chat updates the card without a reload, and a fixed cause removes its item", async ({ page }) => {
  await home(page);
  const review = card(page, id("review"));
  await expect(review.locator("[data-attention-count]")).toContainText("4 plates to review");
  expect(mbChat("review", "-p", id("review"), "--shot", "1", "--kind", "plate", "--decision", "approve").ok).toBe(true);
  await expect(review.locator("[data-attention-count]")).toContainText("3 plates to review", { timeout: 8_000 });
  for (const n of ["2", "3", "4"]) mbChat("review", "-p", id("review"), "--shot", n, "--kind", "plate", "--decision", "approve");
  // nothing left to review: the item is gone, and the stage now asks for its approval instead
  await expect(review.locator("[data-attention-count]")).toContainText("Plates are ready for your approval", { timeout: 8_000 });
  await expect(review.locator("[data-next]")).toHaveText("Next: Approve the plates");
});

test("keyboard reaches every action, and the layout holds on a narrow screen", async ({ page }) => {
  await home(page);
  await page.keyboard.press("Tab");
  const seen: string[] = [];
  for (let i = 0; i < 14; i++) {
    seen.push(await page.evaluate(() => { const e = document.activeElement as HTMLElement; return e?.dataset.filter ? `filter:${e.dataset.filter}` : e?.dataset.resume !== undefined ? "resume" : e?.textContent?.trim() ?? ""; }));
    await page.keyboard.press("Tab");
  }
  expect(seen).toContain("New Project");
  expect(seen).toContain("filter:all");
  expect(seen).toContain("resume");
  // stage lines carry words for a screen reader, not colour alone
  await expect(card(page, id("failed")).locator("[data-stage='clips'] .sr-only")).toHaveText("Clips: blocked");

  await page.setViewportSize({ width: 360, height: 780 });
  const fits = () => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
  expect(await fits()).toBe(true);
  await page.goto(`/p/${id("failed")}?view=overview`);
  await expect(page.locator("[data-section='pipeline']")).toBeVisible();
  expect(await page.locator("main").evaluate((m) => m.scrollWidth <= m.clientWidth)).toBe(true);
});

test("Creative Foundation reads the Feature 004 brief, confirmed entries only, and works without the table", async ({ page }) => {
  // Rows in Feature 004's creative_brief table (migration 0005), in the throwaway database only, removed afterwards.
  const db = `${E2E}/home/motionboard.db`;
  const e = (id: string, text: string, provenance: string, more = {}) => ({ id, text, provenance, ...more });
  const draft = { intention: [e("E1", "A reading the creator never confirmed", "inferred")] };
  const approved = {
    intention: [e("E1", "Let her go without blaming anyone", "confirmed"), e("E2", "A reading nobody confirmed", "inferred")],
    audience: [e("E3", "A held breath that lets go", "confirmed", { aspect: "experience" }), e("E4", "night owls", "confirmed", { aspect: "who" })],
    emotion: { start: e("E5", "longing", "confirmed"),
      stages: [{ id: "E7", label: "acceptance", order: 2, provenance: "confirmed" }, { id: "E6", label: "an unconfirmed ache", order: 1, provenance: "inferred" }],
      aftertaste: e("E8", "an unconfirmed relief", "recommended") },
  };
  const q = (v: unknown) => `'${JSON.stringify(v).replace(/'/g, "''")}'`;
  execFileSync("sqlite3", [db, `
    INSERT INTO creative_brief (id, project_id, version, status, body, created_at, updated_at)
      VALUES ('B1', '${id("review")}', 1, 'draft', ${q(draft)}, '2026-11-28T00:00:00Z', '2026-11-28T00:00:00Z');
    INSERT INTO creative_brief (id, project_id, version, status, body, created_at, updated_at, approved_at, approved_via)
      VALUES ('B2', '${id("done")}', 1, 'approved', ${q(approved)}, '2026-11-28T00:00:00Z', '2026-11-28T00:00:00Z', '2026-11-28T01:00:00Z', 'studio');`]);
  try {
    await login(page);
    const brief = async (pid: string) => (await (await page.request.get(`/api/projects/${pid}`)).json()).overview.brief;
    expect((await (await page.request.get("/api/projects")).json()).brief_available).toBe(true);
    expect(await brief(id("failed"))).toMatchObject({ available: true, status: "none" });
    expect(await brief(id("review"))).toEqual({ available: true, status: "draft", version: 1, revision: null, intention: [], experience: [], emotion: [] });
    expect(await brief(id("done"))).toEqual({ available: true, status: "approved", version: 1, revision: null,
      intention: ["Let her go without blaming anyone"], experience: ["A held breath that lets go"], emotion: ["longing", "acceptance"] });

    await page.goto("/");
    await expect(stage(page, id("done"), "brief")).toHaveAttribute("data-state", "complete");
    await expect(stage(page, id("review"), "brief")).toHaveAttribute("data-state", "in_progress");
    await expect(stage(page, id("failed"), "brief")).toHaveAttribute("data-state", "not_used");

    await page.goto(`/p/${id("done")}?view=overview`);
    const f = page.locator("[data-section='foundation']");
    await expect(f.locator("[data-brief-state]")).toHaveAttribute("data-brief-state", "approved");
    await expect(f).toContainText("Approved v1");
    await expect(f).toContainText("Let her go without blaming anyone");
    await expect(f).toContainText("A held breath that lets go");
    await expect(f).toContainText("longing · acceptance");
    for (const never of ["A reading nobody confirmed", "night owls", "an unconfirmed ache", "an unconfirmed relief"]) await expect(f).not.toContainText(never);

    await page.goto(`/p/${id("review")}?view=overview`);
    await expect(f.locator("[data-brief-state]")).toHaveAttribute("data-brief-state", "draft");
    await expect(f).toContainText("Draft v1");
    await expect(f).toContainText("Nothing in this brief is confirmed by you yet");
    await expect(f).not.toContainText("A reading the creator never confirmed");

    // a brief sent for review is a warning item; the dashboard offers no way to approve it
    execFileSync("sqlite3", [db, "UPDATE creative_brief SET status = 'in_review' WHERE id = 'B1';"]);
    const list = await api(page);
    expect(list.find((p) => p.id === id("review"))!.attention.map((a) => a.kind)).toContain("brief_review");
  } finally {
    execFileSync("sqlite3", [db, "DELETE FROM creative_brief WHERE id IN ('B1', 'B2');"]);
  }
  // The dashboard's own adapter works without the table. (Since Feature 004 the Studio needs schema 5, so a real
  // database always has it and the board itself requires it; this checks only the dashboard's detection.)
  execFileSync("sqlite3", [db, "ALTER TABLE creative_brief RENAME TO creative_brief_away;"]);
  try {
    const home = await (await page.request.get("/api/projects")).json();
    expect(home.brief_available).toBe(false);
    expect(home.projects.find((x: Prod) => x.id === id("done")).stages[0]).toMatchObject({ name: "brief", state: "unavailable" });
  } finally {
    execFileSync("sqlite3", [db, "ALTER TABLE creative_brief_away RENAME TO creative_brief;"]);
  }
});

test("a review opens where it is read: a challenge in the brief's Concepts, a crew review on its shot", async ({ page }) => {
  // Post-merge review, issue 2. Two unresolved reviews in the throwaway database only, removed afterwards: a
  // creative developer's blocking challenge (Feature 004) and a cinematographer's plate review naming shot 2 (003).
  const db = `${E2E}/home/motionboard.db`;
  const pid = id("review");
  mbChat("brief", "start", "-p", pid); // challenges are read in the brief workspace, which needs a brief
  const plate = JSON.stringify([{ shots: [2], observation: "The light falls the wrong way.", recommendation: "Key it from the left." }]);
  execFileSync("sqlite3", [db, `
    INSERT INTO critique (id, project_id, stage, role, verdict, summary, findings, created_at)
      VALUES ('KCH1', '${pid}', 'concept', 'creative_developer', 'blocked', 'The ending lets everyone off too easily.', '[]', '2026-11-28T10:00:00Z');
    INSERT INTO critique (id, project_id, stage, role, verdict, summary, findings, created_at)
      VALUES ('KPL1', '${pid}', 'plate', 'cinematographer', 'revise', 'Shot 2 is lit against the story.', '${plate}', '2026-11-28T10:01:00Z');`]);
  try {
    await login(page);
    const p = (await api(page)).find((x) => x.id === pid)!;
    const challenge = `/p/${pid}/brief?tab=concepts&challenge=KCH1`;
    expect(p.attention.filter((a) => a.kind.startsWith("critique_")).map((a) => [a.kind, a.href, a.action])).toEqual([
      ["critique_blocked", challenge, "Read the challenge"],
      ["critique_revise", `/p/${pid}?view=grid&shot=2`, "Read the review"]]);
    expect(p.next).toEqual({ label: "Read the challenge", href: challenge }); // a blocking challenge comes first

    // the displayed issue names a challenge, never Art Direction
    await page.goto(`/p/${pid}?view=overview`);
    const blocked = page.locator("[data-section='attention'] [data-attention='critique_blocked']");
    await expect(blocked).toContainText("Blocked: Creative developer challenge");
    await expect(blocked).toContainText("· Brief");
    await expect(blocked).toContainText("The ending lets everyone off too easily.");
    await expect(blocked).toContainText("Read the challenge");
    await expect(blocked).not.toContainText("· Art");

    // it opens the brief workspace's Concepts tab with that challenge marked
    await blocked.click();
    await page.waitForURL((u) => u.pathname === `/p/${pid}/brief` && u.searchParams.get("challenge") === "KCH1");
    const shown = page.locator("[data-challenges] [data-challenge='KCH1']");
    await expect(shown).toBeVisible();
    await expect(shown).toHaveAttribute("data-focused", "true");
    await expect(shown).toBeInViewport(); // still in view once the panels above it have loaded
    await expect(shown).toContainText("The ending lets everyone off too easily.");
    await expect(page.locator("[data-brief-document]")).toHaveCount(0); // the Concepts tab, not the brief

    // the crew's plate review opens Grid on the shot it names, with the note in that shot's panel
    await page.goto(`/p/${pid}?view=overview`);
    const revise = page.locator("[data-section='attention'] [data-attention='critique_revise']");
    await expect(revise).toContainText("Cinematographer suggests changes");
    await expect(revise).toContainText("shot 2");
    await revise.click();
    await expect(page).toHaveURL(new RegExp(`/p/${pid}\\?view=grid&shot=2$`));
    await expect(page.locator("aside [data-findings]")).toHaveText("1 review note");

    // the activity names the challenge and links to it too
    await page.goto(`/p/${pid}?view=overview`);
    const act = page.locator("[data-section='activity'] a", { hasText: "Creative developer challenge: blocked" });
    await expect(act).toHaveAttribute("href", challenge);
  } finally {
    execFileSync("sqlite3", [db, "DELETE FROM critique WHERE id IN ('KCH1', 'KPL1');"]);
  }
});

test("forty films load in under a second with a fixed number of queries", async ({ page }) => {
  // 35 more rows copied from one film, in the throwaway database only
  const db = `${E2E}/home/motionboard.db`;
  const sql = Array.from({ length: 35 }, (_, i) =>
    `INSERT INTO project (id, title, folder, song_path, segment_start, segment_end, lyrics, idea, aspect, look, theme, video_backend, synthetic_people, created_at, updated_at, mode, visual_look)
     SELECT 'PERF${String(i).padStart(4, "0")}', 'Perf ${i}', folder || '-perf${i}', song_path, segment_start, segment_end, lyrics, idea, aspect, look, theme, video_backend, synthetic_people, created_at, created_at, mode, visual_look
     FROM project WHERE id = '${id("done")}';`).join("\n");
  execFileSync("sqlite3", [db, sql]);
  try {
    await login(page);
    const t0 = Date.now();
    const list = await api(page);
    const apiMs = Date.now() - t0;
    expect(list.length).toBeGreaterThanOrEqual(40);
    const t1 = Date.now();
    await page.goto("/");
    await expect(page.locator("[data-production='PERF0034']")).toBeVisible();
    const ms = Date.now() - t1;
    console.log(`dashboard: ${list.length} films, list in ${apiMs} ms, page ready in ${ms} ms`);
    expect(apiMs).toBeLessThan(1_000);
    expect(ms).toBeLessThan(1_000);
    await expect(card(page, "PERF0034").locator("[data-status]")).toHaveAttribute("data-status", "not_started");
  } finally {
    execFileSync("sqlite3", [db, "DELETE FROM project WHERE id LIKE 'PERF%';"]);
  }
});

test("a plate whose file is gone shows File missing, not a broken image", async ({ page }) => {
  // A project folder deleted or moved outside Motionboard leaves rows pointing at files that are not there. The
  // plate behind "E2E Review"'s artwork is moved aside in the throwaway folder, and put back afterwards.
  await login(page);
  const p = (await (await page.request.get("/api/projects")).json()).projects
    .find((x: { id: string }) => x.id === id("review")) as { artwork: string };
  expect(p.artwork).toBeTruthy();
  const aside = `${p.artwork}.away`;
  fs.renameSync(p.artwork, aside);
  try {
    const url = `/api/media?path=${encodeURIComponent(p.artwork)}`;
    expect((await page.request.get(url)).status()).toBe(404);
    expect((await page.request.get(`/api/media?path=${encodeURIComponent("/etc/hosts")}`)).status()).toBe(403); // still forbidden
    expect((await page.request.get(`/api/media?path=${encodeURIComponent(`${p.artwork}/../../../../../../etc/nope`)}`)).status()).toBe(403);

    await page.goto("/");
    const art = card(page, id("review")).locator("[data-media-missing]");
    await expect(art).toHaveText("File missing");
    await expect(card(page, id("review")).locator("img")).toHaveCount(0);

    await page.goto(`/p/${id("review")}?view=grid`);
    await expect(page.locator("[data-shot='1'] [data-media-missing]")).toHaveText("File missing");
    await expect(page.locator("[data-shot='2'] img")).toBeVisible(); // the others still show
  } finally {
    fs.renameSync(aside, p.artwork);
  }
});
