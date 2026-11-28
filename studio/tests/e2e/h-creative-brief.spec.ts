// T054: the Creative Brief workspace, end to end, against the stand-in claude command (no model, no network).
// The tests run in order on one project and share its state, the way a creator's sessions would.
import fs from "node:fs";
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { briefProject, claudeCalls, claudeMode, E2E, login, mbChat, RESTRICTIONS } from "./helpers";

test.describe.configure({ mode: "serial" });
const P = () => briefProject();
const assist = () => mbChat("assist", "-p", P(), "--status").data as { assist: string; paused: boolean; active: boolean; via: string };
const entries = (page: Page, section: string, provenance?: string) =>
  page.locator(`[data-brief-document] [data-brief-section='${section}'] [data-entry]`
    + (provenance ? `:has([data-provenance='${provenance}'])` : ""));
const post = (page: Page, url: string, data: Record<string, unknown>) => page.request.post(url, { data: { project_id: P(), ...data },
  headers: { origin: "http://127.0.0.1:4399" } }); // the proxy refuses a write without the Studio's own origin

async function open(page: Page) {
  await login(page);
  await page.goto(`/p/${P()}/brief`);
}
async function say(page: Page, text: string) {
  await page.locator("[data-message]").fill(text);
  await page.getByRole("button", { name: "Send", exact: true }).click();
}

test.beforeAll(() => claudeMode("ok"));
test.afterAll(() => claudeMode("ok"));

test("nothing is sent before consent; declining leaves a brief that is written by hand", async ({ page }) => {
  const before = claudeCalls().length;
  await open(page);
  await page.getByRole("button", { name: "Start a creative brief" }).click();
  await expect(page.locator("[data-brief-status]")).toHaveText("Draft v1");

  // the question, with what is and is not sent, before anything else can happen
  const consent = page.locator("[data-consent]");
  await expect(consent).toContainText("Use your own Claude for creative discovery?");
  await expect(consent.locator("[data-manifest]")).toContainText("What is sent");
  await expect(consent.locator("[data-manifest]")).toContainText("What is never sent");
  await expect(page.locator("[data-message]")).toBeDisabled();
  await expect(page.locator("[data-conversation] [data-why-not]")).toContainText("Answer the question above first.");

  // every assisted route refuses, and no call is made
  for (const [url, data] of [["/api/brief/concepts", {}], ["/api/brief/challenge", {}], ["/api/brainstorm", { answers: {} }]] as const) {
    const r = await post(page, url, data);
    expect(r.status(), url).toBe(409);
    expect((await r.json()).error, url).toBe("CONSENT_REQUIRED");
  }
  expect(assist().assist).toBe("not_asked");

  await consent.getByRole("button", { name: "Not now, I will write it myself" }).click();
  await expect(page.locator("[data-consent]")).toContainText("You are writing this by hand");
  expect(assist()).toMatchObject({ assist: "declined", active: false });

  // by hand: the creator's own entries are confirmed
  const add = page.locator("[data-add='intention']");
  await add.getByPlaceholder("Add this in your own words").fill("Let her go without blaming anyone");
  await add.getByRole("button", { name: "Add as mine" }).click();
  await expect(entries(page, "intention", "confirmed")).toContainText("Let her go without blaming anyone");
  await expect(entries(page, "intention", "confirmed").locator("[data-provenance]")).toContainText("Confirmed by you");
  expect(claudeCalls().length).toBe(before);

  // approval names what is still missing, and cannot be pressed
  await page.locator("[data-approve]").click();
  await expect(page.locator("[data-approve-blocks]")).toContainText("intended audience experience");
  await expect(page.locator("[data-approve-confirm]")).toBeDisabled();
  await page.getByRole("button", { name: "Not yet" }).click();
});

test("allowing starts the conversation; proposals stay Motionboard's until accepted; a model cannot confirm or consent", async ({ page }) => {
  const before = claudeCalls().length;
  await open(page);
  await page.locator("[data-consent]").getByRole("button", { name: "Allow for this project" }).click();
  await expect(page.locator("[data-assist-bar]")).toContainText("Claude is allowed for this project");
  expect(assist()).toMatchObject({ assist: "allowed", active: true, via: "studio" });

  // the exact text of the next call can be read before it is made, and reading it is not a call
  await say(page, "It is about the things we almost said.");
  const reply = page.locator("[data-turn][data-speaker='motionboard']").last();
  await expect(reply).toContainText("Stub reply to turn", { timeout: 30_000 });
  const made = claudeCalls().slice(before);
  expect(made).toHaveLength(1);
  expect(made[0]).toMatchObject({ kind: "discover", args: RESTRICTIONS, holds: [], token: null });
  expect(made[0].cwd).not.toContain("motionboard");

  // the reply claimed "confirmed" for the audience entry and claimed consent: neither sticks
  const proposals = reply.locator("[data-proposals] [data-entry]");
  await expect(proposals).toHaveCount(3);
  await expect(reply.locator("[data-proposals] [data-provenance='confirmed']")).toHaveCount(0);
  await expect(entries(page, "audience", "confirmed")).toHaveCount(0);
  await expect(entries(page, "audience", "inferred")).toContainText("A held breath that finally lets go");
  await expect(entries(page, "boundaries", "recommended").locator("[data-provenance]")).toContainText("Suggested, not accepted");
  await expect(entries(page, "intention", "inferred").locator("[data-provenance]")).toContainText("Motionboard's reading");
  expect(assist()).toMatchObject({ assist: "allowed", via: "studio" });

  // accept one, reject one
  await entries(page, "audience", "inferred").getByRole("button", { name: "Accept" }).click();
  await expect(entries(page, "audience", "confirmed")).toContainText("A held breath that finally lets go");
  await entries(page, "boundaries", "recommended").getByRole("button", { name: "Reject" }).click();
  await expect(entries(page, "boundaries", "rejected")).toHaveCount(1);

  // skip the question: no call, and the turn is recorded
  const asked = claudeCalls().length;
  await reply.locator("[data-question]").first().getByRole("button", { name: "Skip", exact: true }).click();
  await expect(page.locator("[data-turn][data-speaker='creator']").last()).toContainText("skipped");
  expect(claudeCalls().length).toBe(asked);

  // the loudness curve carries no section markers, and sections are reported as not measured
  await expect(page.locator("[data-loudness]")).toBeVisible();
  await expect(page.locator("[data-loudness] text, [data-loudness] line, [data-loudness] rect")).toHaveCount(0);
  await page.getByRole("button", { name: "Sources" }).click();
  await expect(page.locator("[data-not-measured]")).toContainText("Sections are not measured");
});

test("pause holds across a reload and across surfaces; chat resumes what the Studio paused", async ({ page }) => {
  await open(page);
  const before = claudeCalls().length;
  await page.locator("[data-assist-bar]").getByRole("button", { name: "Pause" }).click();
  await expect(page.locator("[data-assist-bar]")).toContainText("Claude is paused for this project");
  await expect(page.locator("[data-message]")).toBeDisabled();
  expect(assist()).toMatchObject({ assist: "allowed", paused: true, active: false });
  const r = await post(page, "/api/brief/challenge", {});
  expect(r.status()).toBe(409);
  expect((await r.json()).error).toBe("CONSENT_REQUIRED");
  expect((await post(page, "/api/brainstorm", { answers: {} })).status()).toBe(409);

  await page.reload();
  await expect(page.locator("[data-assist-bar]")).toContainText("Claude is paused for this project");
  await expect(page.locator("[data-turn]").first()).toBeVisible(); // the conversation and the brief are still there
  await expect(entries(page, "intention", "confirmed")).toContainText("Let her go without blaming anyone");
  expect(claudeCalls().length).toBe(before);

  // one consent state: the chat resumes it, the Studio sees it
  expect(mbChat("assist", "-p", P(), "--resume", "--note", "the creator said resume in chat").ok).toBe(true);
  await page.reload();
  await expect(page.locator("[data-assist-bar]")).toContainText("Claude is allowed for this project");
  await expect(page.locator("[data-message]")).toBeEnabled();
});

test("a failed or unusable reply loses nothing: the message waits, and Try again answers it", async ({ page }) => {
  await open(page);
  await expect(page.locator("[data-turn][data-speaker='motionboard']").first()).toBeVisible();
  const turns = await page.locator("[data-turn][data-speaker='motionboard']").count();
  claudeMode("fail");
  let before = claudeCalls().length;
  await say(page, "Relief. Like finally breathing out.");
  await expect(page.locator("[data-turn-error]")).toContainText("Claude did not answer", { timeout: 30_000 });
  await expect(page.locator("[data-pending]")).toContainText("No reply yet. Your message is saved.");
  expect(claudeCalls().length).toBe(before + 1); // one attempt, no second weaker one
  expect(claudeCalls().at(-1)!.args).toEqual(RESTRICTIONS);

  await page.reload(); // resumable: the pending message is still there after leaving
  await expect(page.locator("[data-pending]")).toBeVisible();
  await expect(page.locator("[data-turn][data-speaker='creator']").last()).toContainText("Relief. Like finally breathing out.");
  await expect(page.locator("[data-turn][data-speaker='motionboard']")).toHaveCount(turns);

  claudeMode("garbage");
  before = claudeCalls().length;
  await page.locator("[data-pending]").getByRole("button", { name: "Try again" }).click();
  await expect(page.locator("[data-turn-error]")).toContainText("not usable", { timeout: 30_000 });
  expect(claudeCalls().length).toBe(before + 2); // asked once more, then reported
  await expect(page.locator("[data-pending]")).toBeVisible();
  await expect(page.locator("[data-turn][data-speaker='motionboard']")).toHaveCount(turns);

  claudeMode("ok");
  await page.locator("[data-pending]").getByRole("button", { name: "Try again" }).click();
  await expect(page.locator("[data-turn][data-speaker='motionboard']")).toHaveCount(turns + 1, { timeout: 30_000 });
  await expect(page.locator("[data-pending]")).toHaveCount(0);
  await expect(page.locator("[data-turn][data-speaker='creator']")
    .filter({ hasText: "Relief. Like finally breathing out." })).toHaveCount(1); // stored once, not once per attempt
});

test("no call when the command is missing, loses a restriction, or was never verified", async ({ page }) => {
  await open(page);
  const before = claudeCalls().length;
  const refusedWith = async (code: string) => {
    for (const [url, data] of [["/api/brief/challenge", {}], ["/api/brief/concepts", { force: true }], ["/api/brainstorm", { answers: {} }]] as const) {
      const r = await post(page, url, data);
      expect(r.status(), `${code} ${url}`).toBe(424);
      expect((await r.json()).error, url).toBe(code);
    }
    await page.reload();
    await expect(page.locator("[data-claude-off]")).toBeVisible();
    await expect(page.locator("[data-message]")).toBeDisabled();
  };

  claudeMode("noflags");
  await refusedWith("CLAUDE_UNRESTRICTED");
  await expect(page.locator("[data-claude-off]")).toContainText("--safe-mode");
  claudeMode("ok");

  const record = path.join(E2E, "home", "claude-restrictions.json");
  const saved = fs.readFileSync(record, "utf8");
  try {
    fs.rmSync(record);
    await refusedWith("CLAUDE_UNVERIFIED");
    fs.writeFileSync(record, JSON.stringify({ ...JSON.parse(saved), version: "0.0.1 (another build)" }));
    await refusedWith("CLAUDE_UNVERIFIED");
  } finally {
    fs.writeFileSync(record, saved);
  }

  const bin = path.join(E2E, "claude");
  try {
    fs.renameSync(bin, `${bin}.away`);
    await refusedWith("CLAUDE_MISSING");
  } finally {
    fs.renameSync(`${bin}.away`, bin);
  }
  expect(claudeCalls().length).toBe(before); // not one model call through all of it

  // by hand still works with no command at all, and it comes back when the command does
  await page.reload();
  await expect(page.locator("[data-claude-off]")).toHaveCount(0);
  await expect(page.locator("[data-message]")).toBeEnabled();
});

test("approval is the creator's, and a later change opens a revision without touching the approved version", async ({ page }) => {
  await open(page);
  await page.locator("[data-approve]").click();
  await expect(page.locator("[data-approve-blocks]")).toHaveCount(0);
  await expect(page.locator("[data-approve-open]")).toBeVisible(); // what stays open is said, not hidden
  await page.locator("[data-approve-confirm]").click();
  await expect(page.locator("[data-brief-status]")).toHaveText("Approved v1");
  const shown = mbChat("brief", "show", "-p", P()).data as { status?: string; version?: number; brief?: { status: string; version: number } };
  expect(shown.brief?.status ?? shown.status).toBe("approved");

  const add = page.locator("[data-add='metaphor']");
  await add.getByPlaceholder("Add this in your own words").fill("Paper boats as words never sent");
  await add.getByRole("button", { name: "Add as mine" }).click();
  await expect(page.locator("[data-brief-status]")).toHaveText("Draft v2");
  await expect(entries(page, "metaphor", "confirmed")).toContainText("Paper boats as words never sent");

  await page.reload(); // the revision is resumable, and v1 is still the approved one
  await expect(page.locator("[data-brief-status]")).toHaveText("Draft v2");
  const history = mbChat("brief", "history", "-p", P()).data as { versions: { version: number; status: string }[] };
  expect(history.versions.map((v) => [v.version, v.status]).sort()).toEqual([[1, "approved"], [2, "draft"]]);
});

test("a recommendation selects nothing; selecting a direction is one explicit action", async ({ page }) => {
  await open(page);
  await page.locator("[data-tab='concepts']").click();
  const before = claudeCalls().length;
  await page.getByRole("button", { name: /^Explore (more )?directions$/ }).click();
  const thin = page.locator("[data-thin]");
  const cards = page.locator("[data-concept]");
  await expect(thin.or(cards.first())).toBeVisible({ timeout: 30_000 });
  if (await thin.isVisible() && !(await cards.count())) await thin.getByRole("button", { name: "Explore anyway" }).click();
  await expect(cards).toHaveCount(3, { timeout: 30_000 });
  const explore = claudeCalls().slice(before).filter((c) => c.kind === "concepts");
  expect(explore.length).toBeGreaterThan(0);
  expect(explore.every((c) => JSON.stringify(c.args) === JSON.stringify(RESTRICTIONS))).toBe(true);

  // recommended, and still nothing selected
  await expect(page.locator("[data-recommendation]")).toContainText("An argument, not a decision");
  await expect(page.locator("[data-concept='Stub Room'] [data-recommended]")).toBeVisible();
  await expect(page.locator("[data-recommended]")).toHaveCount(1);
  await expect(page.locator("[data-concept][data-status='selected']")).toHaveCount(0);
  await expect(page.locator("[data-recommendation-state]")).toHaveText("Not answered");

  // agreeing with the recommendation is not a selection
  await page.locator("[data-recommendation]").getByRole("button", { name: "I agree" }).click();
  await expect(page.locator("[data-recommendation-state]")).toHaveText("You agreed");
  await expect(page.locator("[data-concept][data-status='selected']")).toHaveCount(0);
  const listed = mbChat("concepts", "list", "-p", P()).data as { concepts: { title: string; status: string }[] };
  expect(listed.concepts.filter((c) => c.status === "selected")).toEqual([]);

  // the creator selects a different one, explicitly
  await page.locator("[data-concept='Stub Boats'] [data-select]").click();
  await expect(page.locator("[data-concept='Stub Boats']")).toHaveAttribute("data-status", "selected");
  await expect(page.locator("[data-concept][data-status='selected']")).toHaveCount(1);
  await expect(page.locator("[data-concept='Stub Room']")).not.toHaveAttribute("data-status", "selected");

  // a challenge is read, and changes nothing
  await page.getByRole("button", { name: "Challenge the brief" }).click();
  await expect(page.locator("[data-challenges]")).toContainText("The last feeling is named, not earned.", { timeout: 30_000 });
  await expect(page.locator("[data-concept][data-status='selected']")).toHaveCount(1);
});

test("withdrawing stops every assisted route and keeps the work", async ({ page }) => {
  await open(page);
  const before = claudeCalls().length;
  await page.locator("[data-assist-bar]").getByRole("button", { name: "Stop using Claude for this project" }).click();
  await expect(page.locator("[data-consent]")).toContainText("You are writing this by hand");
  expect(assist()).toMatchObject({ assist: "declined", active: false });
  for (const [url, data] of [["/api/brief/concepts", {}], ["/api/brief/challenge", {}], ["/api/brainstorm", { answers: {} }]] as const) {
    expect((await post(page, url, data)).status(), url).toBe(409);
  }
  // the crew's text bundle is under the same consent
  let refusal = "";
  try { mbChat("assist", "context", "-p", P(), "--for", "director"); } catch (e) { refusal = String((e as { stdout?: Buffer }).stdout ?? ""); }
  expect(JSON.parse(refusal.trim().split("\n").pop()!)).toMatchObject({ ok: false, error: { code: "CONSENT_REQUIRED" } });
  expect(claudeCalls().length).toBe(before);

  await expect(page.locator("[data-message]")).toBeDisabled();
  await expect(page.locator("[data-turn]").first()).toBeVisible();
  await expect(entries(page, "metaphor", "confirmed")).toContainText("Paper boats as words never sent");
  await page.locator("[data-tab='concepts']").click();
  await expect(page.locator("[data-concept='Stub Boats']")).toHaveAttribute("data-status", "selected");
});
