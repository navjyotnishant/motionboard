// Suggestions the creator asks for inside the brief: one field, the idea, the emotional architecture. The stand-in
// claude command answers; every suggestion stays temporary until the creator saves it, and a failure leaves their
// text as it was. One click is one model call.
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { claudeCalls, claudeMode, ENGINE, login, mbChat } from "./helpers";

const FIELDS = ["intention", "audience", "metaphor", "characters", "boundaries", "preferences", "production", "rationale"];
const IDEA = "a man who keeps the light on for someone who only comes when it is cold";
let pid = "";

test.beforeAll(() => {
  const made = mbChat("project", "new", "--title", "E2E Assist", "--song", path.join(ENGINE, "tests/fixtures/song10s.wav"),
    "--lyrics-file", path.join(ENGINE, "tests/fixtures/lyrics.txt"), "--idea", IDEA);
  pid = made.project;
  expect(mbChat("analyze", "-p", pid).ok).toBe(true);
  expect(mbChat("brief", "start", "-p", pid).ok).toBe(true);
  expect(mbChat("assist", "-p", pid, "--allow", "--note", "yes, for the e2e brief").ok).toBe(true);
});
test.afterEach(() => claudeMode("ok"));

async function open(page: Page) {
  await login(page);
  await page.goto(`/p/${pid}/brief`);
  await page.locator("[data-brief-document]").waitFor();
  await expect(page.locator("[data-assist-bar]")).toBeVisible();
}
const pending = () => mbChat("brief", "show", "-p", pid, "--pending").data.body;
const entries = (section: string) => (pending()[section] || []) as { text: string; provenance: string }[];

test("every supported field offers AI suggest, enabled while Claude is allowed", async ({ page }) => {
  await open(page);
  for (const f of FIELDS) await expect(page.locator(`[data-add='${f}'] [data-ai='${f}']`)).toBeEnabled();
  await expect(page.locator("[data-add='open_questions'] [data-ai]")).toHaveCount(0);
  await expect(page.locator("[data-ai='idea']")).toBeEnabled();
  await expect(page.locator("[data-ai='emotion']")).toBeEnabled();
});

test("a field suggestion is temporary: regenerate, edit, then only Add as mine stores it", async ({ page }) => {
  await open(page);
  const calls = claudeCalls().length;
  await page.locator("[data-add='intention'] [data-ai='intention']").click();
  const box = page.locator("[data-suggestion='intention']");
  await expect(box.locator("[data-suggestion-text]")).toHaveValue(/Stub suggestion for intention/);
  expect(claudeCalls().length).toBe(calls + 1); // one click, one call
  expect(entries("intention")).toHaveLength(0); // shown, not stored
  const first = await box.locator("[data-suggestion-text]").inputValue();
  await box.locator("[data-suggestion-regenerate]").click();
  await expect(box.locator("[data-suggestion-text]")).not.toHaveValue(first);
  expect(entries("intention")).toHaveLength(0);
  await box.locator("[data-suggestion-text]").fill("Being needed is not being loved.");
  await box.locator("[data-suggestion-add]").click();
  await expect(page.locator("[data-section='intention']").filter({ hasText: "Being needed is not being loved." })).toBeVisible();
  await expect(box).toHaveCount(0);
  expect(entries("intention")).toEqual([expect.objectContaining({ text: "Being needed is not being loved.", provenance: "confirmed" })]);
});

test("the selected kind reaches the prompt; enhancing keeps the draft until the creator chooses", async ({ page }) => {
  await open(page);
  const row = page.locator("[data-add='boundaries']");
  await row.locator("select").selectOption("avoid");
  await row.locator("input").fill("no rain");
  await row.locator("[data-ai='boundaries']").click();
  const box = page.locator("[data-suggestion='boundaries']");
  await expect(box.locator("[data-suggestion-text]")).toHaveValue(/^Sharper: no rain/);
  await expect(box).toContainText("avoid");
  expect(claudeCalls().at(-1)!.kind).toBe("suggest_field");
  await expect(row.locator("input")).toHaveValue("no rain"); // the draft is untouched
  await box.locator("[data-suggestion-discard]").click();
  await expect(box).toHaveCount(0);
  await expect(row.locator("input")).toHaveValue("no rain");
  await row.locator("[data-ai='boundaries']").click();
  await expect(box.locator("[data-suggestion-put]")).toHaveText("Replace my text in the field");
  await box.locator("[data-suggestion-put]").click();
  await expect(row.locator("input")).toHaveValue(/^Sharper: no rain/);
  expect(entries("boundaries")).toHaveLength(0);
});

test("a failed or unusable answer leaves the creator's text and the brief untouched", async ({ page }) => {
  await open(page);
  const row = page.locator("[data-add='characters']");
  await row.locator("input").fill("HIM, who waits");
  const before = JSON.stringify(pending());
  for (const mode of ["fail", "garbage"] as const) {
    claudeMode(mode);
    await row.locator("[data-ai='characters']").click();
    await expect(row.locator("[data-ai-error]")).toContainText("Your text is unchanged.");
    await expect(row.locator("input")).toHaveValue("HIM, who waits");
    await expect(page.locator("[data-suggestion='characters']")).toHaveCount(0);
  }
  await expect(row.locator("[data-ai-error]")).toContainText("could not be used");
  expect(JSON.stringify(pending())).toBe(before);
});

test("enhance idea: original beside the proposal, use it, save it; project and brief agree", async ({ page }) => {
  await open(page);
  await expect(page.locator("[data-idea-text]")).toContainText(IDEA);
  await page.locator("[data-ai='idea']").click();
  const compare = page.locator("[data-idea-compare]");
  await expect(compare.locator("[data-idea-original]")).toHaveText(IDEA);
  await expect(compare.locator("[data-idea-proposal]")).toHaveValue(`${IDEA}, until the night he stops waiting`);
  await compare.locator("[data-idea-keep]").click(); // keep original: nothing changes
  await expect(compare).toHaveCount(0);
  await expect(page.locator("[data-idea-text]")).toHaveText(`Idea: ${IDEA}`);
  await page.locator("[data-ai='idea']").click();
  await compare.locator("[data-idea-proposal]").fill("He keeps the light on until the night he turns it off.");
  await compare.locator("[data-idea-use]").click();
  await expect(page.locator("[data-idea-input]")).toHaveValue("He keeps the light on until the night he turns it off.");
  expect(pending().identity.supplied.idea).toBe(IDEA); // used, not saved
  await page.locator("[data-idea-save]").click();
  await expect(page.locator("[data-idea-text]")).toHaveText("Idea: He keeps the light on until the night he turns it off.");
  expect(pending().identity.supplied.idea).toBe("He keeps the light on until the night he turns it off.");
  // The project's own idea (what `sources` reads from the project row) changed with it.
  expect(mbChat("brief", "sources", "-p", pid).data.supplied.idea).toBe("He keeps the light on until the night he turns it off.");
});

test("arc: a proposal is previewed, loaded into the editor and saved only as the creator's", async ({ page }) => {
  await open(page);
  await page.locator("[data-ai='emotion']").click();
  const prop = page.locator("[data-arc-suggestion]");
  await expect(prop.locator("[data-arc-stage]")).toHaveCount(3);
  await expect(prop).toContainText("a reading, not measured");
  await expect(prop).toContainText("left out for stage 3"); // 9999 s is past the segment
  expect(pending().emotion?.stages ?? []).toHaveLength(0);
  await prop.locator("[data-arc-use]").click();
  const editor = page.locator("[data-arc-editor]");
  await expect(editor.locator("[data-arc-from-suggestion]")).toBeVisible();
  await expect(editor.locator("input[placeholder='the emotion']")).toHaveCount(3);
  await editor.locator("input[placeholder='the emotion']").nth(2).fill("letting go");
  expect(pending().emotion?.stages ?? []).toHaveLength(0);
  await editor.getByRole("button", { name: "Save as mine" }).click();
  await expect(page.locator("[data-stage='letting go']")).toBeVisible();
  const stages = pending().emotion.stages as { label: string; provenance: string; peak?: boolean }[];
  expect(stages.map((s) => s.label)).toEqual(["devotion", "clarity", "letting go"]);
  expect(stages.every((s) => s.provenance === "confirmed")).toBe(true);
});

test("paused consent disables the actions, and the server refuses the request too", async ({ page }) => {
  expect(mbChat("assist", "-p", pid, "--pause", "--note", "hold off").ok).toBe(true);
  try {
    await open(page);
    await expect(page.locator("[data-ai='intention']")).toBeDisabled();
    await expect(page.locator("[data-ai='idea']")).toBeDisabled();
    const calls = claudeCalls().length;
    const r = await page.request.post("/api/brief/suggest", { data: { project_id: pid, for: "field", section: "intention" },
      headers: { origin: "http://127.0.0.1:4399" } }); // the proxy refuses a write without the Studio's own origin
    expect(r.status()).toBe(409);
    expect((await r.json()).error).toBe("CONSENT_REQUIRED");
    expect(claudeCalls().length).toBe(calls);
  } finally {
    mbChat("assist", "-p", pid, "--resume", "--note", "go on");
  }
});

test("a suggestion saved after the brief changed is refused, shown, and can be added anyway", async ({ page }) => {
  await open(page);
  await page.locator("[data-add='rationale'] [data-ai='rationale']").click();
  const box = page.locator("[data-suggestion='rationale']");
  await box.locator("[data-suggestion-text]").waitFor();
  expect(mbChat("brief", "set", "-p", pid, "--section", "preferences", "--kind", "creative_freedom", "--text", "the light can be any colour").ok).toBe(true);
  await box.locator("[data-suggestion-add]").click();
  await expect(box.locator("[data-suggestion-conflict]")).toContainText("nothing was saved");
  expect(entries("rationale")).toHaveLength(0);
  await box.locator("[data-suggestion-add-anyway]").click();
  await expect(box).toHaveCount(0);
  expect(entries("rationale")).toHaveLength(1);
});

test("every suggestion's prompt can be read: before sending from the consent bar, and after, with the result", async ({ page }) => {
  await open(page);
  const calls = claudeCalls().length;
  await page.locator("[data-prompt-choice]").selectOption("idea");
  await page.locator("[data-show-prompt]").click();
  await expect(page.locator("[data-prompt]")).toContainText("asked for help with the idea");
  await page.locator("[data-prompt-choice]").selectOption("field:boundaries");
  await page.locator("[data-show-prompt]").click();
  await expect(page.locator("[data-prompt]")).toContainText("Section: boundaries (kind: non_negotiable)");
  await page.locator("[data-prompt-choice]").selectOption("emotion");
  await page.locator("[data-show-prompt]").click();
  await expect(page.locator("[data-prompt]")).toContainText("asked for a proposed emotional");
  expect(claudeCalls().length).toBe(calls); // reading a prompt calls no model
  await page.locator("[data-add='metaphor'] [data-ai='metaphor']").click();
  const sent = page.locator("[data-suggestion='metaphor'] [data-sent-prompt]");
  await sent.locator("summary").click();
  await expect(sent.locator("pre")).toContainText("Section: metaphor");
  expect(claudeCalls().length).toBe(calls + 1);
});
