// Post-merge review, issue 3: Quick Start fails safely. Three usable concepts or none; no cards unless the engine
// saved all three and their shot lists were written. The route runs here with the model, the engine and the
// database replaced, so every failure can be forced.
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
    const r = readConcepts({ concepts: [concept("A", { mode: "nope", look: "nope" }), concept("B"), concept("C", { look: "cosmic" })] }, MODES, LOOKS);
    expect(r.ok).toBe(true);
    if (!r.ok) return;
    expect(r.concepts.map((c) => [c.title, c.mode, c.look])).toEqual([["A", "two-lovers", "origami"], ["B", "two-lovers", "origami"], ["C", "two-lovers", "cosmic"]]);
  });

  it("keeps the first three of a longer answer", () => {
    const r = readConcepts({ concepts: [...three(), concept("Extra")] }, MODES, LOOKS);
    expect(r.ok && r.concepts.map((c) => c.title)).toEqual(["Rivers", "Letters", "Rooms"]);
  });

  it.each([
    [{ concepts: [concept("Only")] }, "the answer has 1 concept, not 3"],
    [{ concepts: [concept("A"), concept("B")] }, "the answer has 2 concepts, not 3"],
    [{ concepts: [] }, "the answer has 0 concepts, not 3"],
    [{ ideas: three() }, "the answer has no list of concepts"],
    [null, "the answer has no list of concepts"],
    [{ concepts: "three" }, "the answer has no list of concepts"],
  ])("refuses an incomplete answer %#", (answer, why) => {
    expect(readConcepts(answer, MODES, LOOKS)).toEqual({ ok: false, why });
  });

  it.each([
    [[concept("A"), concept("   "), concept("C")], /^concept 2: title/],
    [[concept("A"), concept("B"), { title: "C" }], /^concept 3: mode/],
    [[concept("A"), concept("B", { shots: [{ visual: "no action" }] }), concept("C")], /^concept 2: shots\.0\.action/],
    [[concept("A"), "a string", concept("C")], /^concept 2:/],
  ])("refuses a malformed concept and names it %#", (concepts, why) => {
    const r = readConcepts({ concepts }, MODES, LOOKS);
    expect(r.ok).toBe(false);
    if (!r.ok) expect(r.why).toMatch(why);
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
}));
vi.mock("next/server", async (orig) => ({ ...(await orig<typeof import("next/server")>()), connection: async () => {} }));
vi.mock("@/lib/db", () => ({ raw: () => ({ prepare: () => ({ get: () => ({ id: "PROJ1", folder: h.folder }) }) }) }));
vi.mock("@/lib/claude", async (orig) => ({ ...(await orig<typeof import("@/lib/claude")>()),
  askClaude: async () => { h.asked++; return h.answers.shift() ?? { ok: false, code: "CLAUDE_FAILED", message: "no more answers" }; } }));
vi.mock("@/lib/mb", async (orig) => ({ ...(await orig<typeof import("@/lib/mb")>()),
  runMb: async (args: string[]) => {
    h.commands.push(args);
    if (args[0] === "concepts" && args[1] === "prompt") {
      return { ok: true, command: "mb concepts prompt", data: { prompt: "p", modes: MODES, looks: LOOKS }, verified: [], not_verified: [], next: null };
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
    h.answers = []; h.asked = 0; h.commands = []; h.add = added(3);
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
      reply({ concepts: [concept("A"), { title: "B" }, concept("C")] })], /concept 2: mode/],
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
