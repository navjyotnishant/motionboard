// Post-merge review, issue 3: Quick Start fails safely. Exactly three concepts, each with exactly the asked number
// of shot ideas, or none; no cards unless the engine saved all three and their shot lists were written. The route
// runs here with the model, the engine and the database replaced, so every failure can be forced.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readConcepts, savedIds } from "@/lib/quickstart";

const MODES = ["two-lovers", "mood-loop"];
const LOOKS = ["origami", "cosmic"];
const concept = (title: string, over: Record<string, unknown> = {}) => ({ title, premise: `${title}.`, hero_image_idea: "",
  mode: "two-lovers", look: "origami", sample_shots: ["a", "b", "c"], shots: [{ action: `she folds ${title}` }], ...over });
const three = () => [concept("Rivers"), concept("Letters"), concept("Rooms")];

describe("readConcepts", () => {
  it("accepts three, keeps mode and look to what the engine offers", () => {
    const r = readConcepts({ concepts: [concept("A", { mode: "nope", look: "nope" }), concept("B"), concept("C", { look: "cosmic" })] }, MODES, LOOKS, 1);
    expect(r.ok).toBe(true);
    if (!r.ok) return;
    expect(r.concepts.map((c) => [c.title, c.mode, c.look])).toEqual([["A", "two-lovers", "origami"], ["B", "two-lovers", "origami"], ["C", "two-lovers", "cosmic"]]);
  });

  it.each([
    [{ concepts: [...three(), concept("Extra")] }, "the answer has 4 concepts, not 3"], // never trimmed to three
    [{ concepts: [concept("Only")] }, "the answer has 1 concept, not 3"],
    [{ concepts: [concept("A"), concept("B")] }, "the answer has 2 concepts, not 3"],
    [{ concepts: [] }, "the answer has 0 concepts, not 3"],
    [{ ideas: three() }, "the answer has no list of concepts"],
    [null, "the answer has no list of concepts"],
    [{ concepts: "three" }, "the answer has no list of concepts"],
  ])("refuses an answer without exactly three concepts %#", (answer, why) => {
    expect(readConcepts(answer, MODES, LOOKS, 1)).toEqual({ ok: false, why });
  });

  it.each([
    [[concept("A"), concept("   "), concept("C")], /^concept 2: title/],
    [[concept("A"), concept("B"), { title: "C", shots: [{ action: "x" }] }], /^concept 3: mode/],
    [[concept("A"), concept("B", { shots: [{ visual: "no action" }] }), concept("C")], /^concept 2: shots\.0\.action/],
    [[concept("A"), "a string", concept("C")], /^concept 2 has no shot ideas/],
  ])("refuses a malformed concept and names it %#", (concepts, why) => {
    const r = readConcepts({ concepts }, MODES, LOOKS, 1);
    expect(r.ok).toBe(false);
    if (!r.ok) expect(r.why).toMatch(why);
  });
});

describe("readConcepts: the shot count the prompt asked for", () => {
  const ideas = (n: number) => Array.from({ length: n }, (_, i) => ({ action: `she folds boat ${i + 1}` }));
  const withShots = (...counts: (number | null)[]) => ({ concepts: counts.map((n, i) => {
    const c: Record<string, unknown> = concept(`C${i + 1}`, { shots: n === null ? undefined : ideas(n) });
    if (n === null) delete c.shots;
    return c;
  }) });

  it("accepts exactly the asked number in every concept", () => {
    const r = readConcepts(withShots(3, 3, 3), MODES, LOOKS, 3);
    expect(r.ok && r.concepts.map((c) => c.shots.length)).toEqual([3, 3, 3]);
  });

  it.each([
    ["a missing list", withShots(3, null, 3), "concept 2 has no shot ideas, not 3"],
    ["a list that is not a list", { concepts: [concept("A", { shots: ideas(3) }), concept("B", { shots: "three" }), concept("C", { shots: ideas(3) })] },
      "concept 2 has no shot ideas, not 3"],
    ["an empty list", withShots(3, 3, 0), "concept 3 has 0 shot ideas, not 3"],
    ["too few", withShots(2, 3, 3), "concept 1 has 2 shot ideas, not 3"],
    ["one", withShots(3, 1, 3), "concept 2 has 1 shot idea, not 3"],
    ["too many", withShots(3, 3, 4), "concept 3 has 4 shot ideas, not 3"],
  ])("refuses %s, never padding it from the mode", (_, answer, why) => {
    expect(readConcepts(answer, MODES, LOOKS, 3)).toEqual({ ok: false, why });
  });
});

describe("savedIds", () => {
  const report = (ok: boolean, concepts?: unknown) => ({ ok, data: concepts === undefined ? {} : { concepts } });
  it("returns the ids only when every concept was saved", () => {
    expect(savedIds(report(true, [{ id: "C1" }, { id: "C2" }, { id: "C3" }]), 3)).toEqual(["C1", "C2", "C3"]);
    expect(savedIds(report(false, [{ id: "C1" }, { id: "C2" }, { id: "C3" }]), 3)).toBeNull();
    expect(savedIds(report(true, [{ id: "C1" }]), 3)).toBeNull();
    expect(savedIds(report(true, [{ id: "C1" }, { id: "" }, { id: "C3" }]), 3)).toBeNull();
    expect(savedIds(report(true, [{ id: "C1" }, {}, { id: "C3" }]), 3)).toBeNull();
    expect(savedIds(report(true), 3)).toBeNull();
  });
});

// ---- the route, with its collaborators replaced ----
const h = vi.hoisted(() => ({
  answers: [] as ({ ok: true; text: string } | { ok: false; code: string; message: string })[],
  asked: 0,
  add: null as null | ((args: string[]) => unknown),
  commands: [] as string[][],
  folder: "",
  shots: 1 as number | undefined,
}));
vi.mock("next/server", async (orig) => ({ ...(await orig<typeof import("next/server")>()), connection: async () => {} }));
vi.mock("@/lib/db", () => ({ raw: () => ({ prepare: () => ({ get: () => ({ id: "PROJ1", folder: h.folder }) }) }) }));
vi.mock("@/lib/claude", async (orig) => ({ ...(await orig<typeof import("@/lib/claude")>()),
  askClaude: async () => { h.asked++; return h.answers.shift() ?? { ok: false, code: "CLAUDE_FAILED", message: "no more answers" }; } }));
vi.mock("@/lib/mb", async (orig) => ({ ...(await orig<typeof import("@/lib/mb")>()),
  runMb: async (args: string[]) => {
    h.commands.push(args);
    if (args[0] === "concepts" && args[1] === "prompt") {
      return { ok: true, command: "mb concepts prompt", data: { prompt: "p", modes: MODES, looks: LOOKS, shots: h.shots }, verified: [], not_verified: [], next: null };
    }
    return h.add!(args);
  } }));

const added = (n: number) => () => ({ ok: true, command: "mb concepts add", verified: [], not_verified: [], next: null,
  data: { concepts: Array.from({ length: n }, (_, i) => ({ id: `CPT${i + 1}`, title: `t${i}`, premise: "" })) } });
const refused = () => ({ ok: false, command: "mb concepts add", data: {}, verified: [], not_verified: [], next: null,
  error: { code: "INTERNAL", message: "IntegrityError: e2e: concepts cannot be saved" } });
const reply = (body: unknown) => ({ ok: true as const, text: `Here: ${JSON.stringify(body)}` });

async function post() {
  const { POST } = await import("@/app/api/brainstorm/route");
  const r = await POST(new Request("http://x/api/brainstorm", { method: "POST", body: JSON.stringify({ project_id: "PROJ1", answers: {} }) }));
  return { status: r.status, body: await r.json() };
}
const conceptsDir = () => path.join(h.folder, "concepts");
const leftover = () => (fs.existsSync(conceptsDir()) ? fs.readdirSync(conceptsDir()) : []);
const adds = () => h.commands.filter((c) => c[0] === "concepts" && c[1] === "add");

describe("POST /api/brainstorm", () => {
  beforeEach(() => {
    h.folder = fs.mkdtempSync(path.join(os.tmpdir(), "mb-quick-"));
    h.answers = []; h.asked = 0; h.commands = []; h.add = added(3); h.shots = 1;
  });
  afterEach(() => fs.rmSync(h.folder, { recursive: true, force: true }));

  it("returns three saved cards, each with its id and its shot list on disk", async () => {
    h.answers = [reply({ concepts: three() })];
    const { status, body } = await post();
    expect(status).toBe(200);
    expect(body.concepts.map((c: { id: string; title: string }) => [c.id, c.title])).toEqual([["CPT1", "Rivers"], ["CPT2", "Letters"], ["CPT3", "Rooms"]]);
    for (const c of body.concepts) expect(JSON.parse(fs.readFileSync(c.shots_file, "utf8")).shots).toEqual(c.shots);
    expect(adds()).toHaveLength(1);
  });

  it("asks once more for an incomplete answer, then saves the complete one", async () => {
    h.answers = [reply({ concepts: [concept("Only")] }), reply({ concepts: three() })];
    const { status, body } = await post();
    expect(status).toBe(200);
    expect(h.asked).toBe(2);
    expect(body.concepts).toHaveLength(3);
  });

  it.each([
    ["one concept, twice", [reply({ concepts: [concept("Only")] }), reply({ concepts: [concept("Only")] })], /1 concept, not 3/],
    ["prose, twice", [{ ok: true as const, text: "I'd rather chat." }, { ok: true as const, text: "Still chatting." }], /no JSON/],
    ["a malformed concept, twice", [reply({ concepts: [concept("A"), { title: "B" }, concept("C")] }),
      reply({ concepts: [concept("A"), { title: "B" }, concept("C")] })], /concept 2 has no shot ideas/],
    ["four concepts, twice", [reply({ concepts: [...three(), concept("Extra")] }), reply({ concepts: [...three(), concept("Extra")] })],
      /4 concepts, not 3/],
    ["a short shot list, twice", [reply({ concepts: [concept("A"), concept("B", { shots: [] }), concept("C")] }),
      reply({ concepts: [concept("A"), concept("B", { shots: [] }), concept("C")] })], /concept 2 has 0 shot ideas, not 1/],
    ["a long shot list, twice", [reply({ concepts: [concept("A"), concept("B"), concept("C", { shots: [{ action: "a" }, { action: "b" }] })] }),
      reply({ concepts: [concept("A"), concept("B"), concept("C", { shots: [{ action: "a" }, { action: "b" }] })] })], /concept 3 has 2 shot ideas, not 1/],
  ])("refuses %s: no save, no files, no cards", async (_, answers, why) => {
    h.answers = answers;
    const { status, body } = await post();
    expect(status).toBe(502);
    expect(body.error).toBe("BAD_ANSWER");
    expect(body.message).toMatch(why);
    expect(body.concepts).toBeUndefined();
    expect(adds()).toHaveLength(0);
    expect(leftover()).toEqual([]);
  });

  it("asks once more for an incomplete shot list, then saves the complete answer", async () => {
    h.shots = 2;
    const two = (t: string) => concept(t, { shots: [{ action: "a" }, { action: "b" }] });
    h.answers = [reply({ concepts: [two("A"), concept("B"), two("C")] }), reply({ concepts: [two("A"), two("B"), two("C")] })];
    const { status, body } = await post();
    expect(status).toBe(200);
    expect(h.asked).toBe(2);
    expect(body.concepts.map((c: { shots: unknown[] }) => c.shots.length)).toEqual([2, 2, 2]);
  });

  it("refuses without asking when the prompt gave no shot count", async () => {
    h.shots = undefined;
    h.answers = [reply({ concepts: three() })];
    const { status, body } = await post();
    expect(status).toBe(500);
    expect(body.error).toBe("INTERNAL");
    expect(h.asked).toBe(0);
    expect(adds()).toHaveLength(0);
  });

  it("does not report success when the engine refuses to save", async () => {
    h.answers = [reply({ concepts: three() })];
    h.add = refused;
    const { status, body } = await post();
    expect(status).toBe(500);
    expect(body).toMatchObject({ error: "SAVE_FAILED", cause: "INTERNAL" });
    expect(body.message).toContain("e2e: concepts cannot be saved");
    expect(body.concepts).toBeUndefined();
    expect(leftover()).toEqual([]); // neither the brainstorm file nor any shot list is left behind
  });

  it("does not report success when the engine saved fewer than three", async () => {
    h.answers = [reply({ concepts: three() })];
    h.add = added(1);
    const { status, body } = await post();
    expect(status).toBe(500);
    expect(body.error).toBe("SAVE_FAILED");
    expect(body.message).toContain("the engine saved 1 of 3");
    expect(body.concepts).toBeUndefined();
    expect(leftover()).toEqual([]);
  });

  it("does not report success when the shot lists cannot be written", async () => {
    h.answers = [reply({ concepts: three() })];
    h.add = () => { // the engine saves, then the folder becomes unwritable before the shot lists
      fs.chmodSync(conceptsDir(), 0o500);
      return added(3)();
    };
    try {
      const { status, body } = await post();
      expect(status).toBe(500);
      expect(body.error).toBe("SAVE_FAILED");
      expect(body.message).toContain("shot lists could not be written");
      expect(body.concepts).toBeUndefined();
    } finally {
      fs.chmodSync(conceptsDir(), 0o700);
    }
    expect(leftover().filter((f) => f.startsWith("shots-"))).toEqual([]);
  });

  it("passes a model failure through and saves nothing", async () => {
    h.answers = [{ ok: false, code: "CLAUDE_FAILED", message: "rate limited" }];
    const { status, body } = await post();
    expect(status).toBe(502);
    expect(body).toMatchObject({ error: "CLAUDE_FAILED" });
    expect(adds()).toHaveLength(0);
  });
});
