// T054: the brief's view model, and the bridge actions for the brief, consent and concepts.
import { describe, expect, it } from "vitest";
import { allEntries, approvalBlocks, arcLayout, assistActive, challengeLabel, changeLines, entriesOf, grouped, openQuestions,
  PROVENANCE, SECTIONS, statusLabel, textOf, unconfirmed, type Body, type Entry } from "@/lib/brief";
import { ACTION_NAMES, build, MbBridgeError } from "@/lib/mb";

const e = (id: string, provenance: Entry["provenance"], text: string, over: Partial<Entry> = {}): Entry =>
  ({ id, provenance, text, ...over });
const body = (): Body => ({
  identity: { title: "Almost Yours" },
  intention: [e("E1", "inferred", "a study of restraint", { reasoning: "sparse" }), e("E2", "confirmed", "let her go"),
    e("E3", "rejected", "make it loud"), e("E4", "recommended", "end on the door", { reasoning: "it closes" })],
  audience: [e("E5", "confirmed", "night owls", { aspect: "who" })],
  emotion: { start: e("E6", "confirmed", "longing"),
    stages: [{ id: "E8", label: "acceptance", order: 2, provenance: "confirmed" },
      { id: "E7", label: "ache", order: 1, provenance: "inferred", from: 2, to: 6, peak: true, reasoning: "r" }],
    resolution: { type: "resolved", entry: e("E9", "confirmed", "she lets go") }, aftertaste: e("E10", "inferred", "relief", { reasoning: "r" }) },
  direction: { entries: [e("E11", "confirmed", "told backwards")] },
  open_questions: [e("E12", "confirmed", "does HE appear?"), e("E13", "confirmed", "one room?", { resolved: true }),
    e("E14", "recommended", "which ending?", { reasoning: "r" })],
});

describe("provenance", () => {
  it("has twelve sections and a distinct wording for each provenance", () => {
    expect(SECTIONS).toHaveLength(12);
    const labels = Object.values(PROVENANCE).map((p) => p.label);
    expect(new Set(labels).size).toBe(4);
    expect(labels).toEqual(["Confirmed by you", "Motionboard's reading", "Suggested, not accepted", "Rejected"]);
  });

  it("groups a section so the creator's entries come first and a reading is never mixed in with them", () => {
    const g = grouped(entriesOf(body(), "intention"));
    expect(g.map((x) => x.provenance)).toEqual(["confirmed", "inferred", "recommended", "rejected"]);
    expect(g[0].entries.map(textOf)).toEqual(["let her go"]);
  });

  it("reads the emotional architecture in order, stages by their order", () => {
    expect(entriesOf(body(), "emotion").map(textOf)).toEqual(["longing", "ache", "acceptance", "she lets go", "relief"]);
    expect(allEntries(body())).toHaveLength(14);
    expect(entriesOf(body(), "identity")).toEqual([]);
    expect(entriesOf({}, "boundaries")).toEqual([]);
  });

  it("counts what is open and what is not the creator's", () => {
    expect(openQuestions(body()).map((x) => x.id)).toEqual(["E12", "E14"]);
    expect(unconfirmed(body()).map((x) => x.entry.id)).toEqual(["E1", "E4", "E7", "E10"]);
  });
});

describe("approval", () => {
  it("names the two things only the creator can supply, and nothing else", () => {
    expect(approvalBlocks({})).toHaveLength(2);
    const b = body();
    expect(approvalBlocks(b)).toEqual(["The intended audience experience has no entry confirmed by you."]);
    b.audience.push(e("E20", "inferred", "a held breath", { aspect: "experience", reasoning: "r" }));
    expect(approvalBlocks(b)).toHaveLength(1); // a reading does not count
    b.audience.push(e("E21", "confirmed", "a held breath", { aspect: "experience" }));
    expect(approvalBlocks(b)).toEqual([]);
    b.intention = b.intention.filter((x: Entry) => x.provenance !== "confirmed");
    expect(approvalBlocks(b)).toEqual(["The creative intention has no entry confirmed by you."]);
  });
});

describe("the arc", () => {
  it("lays timed stages on the segment and says whose the time range is", () => {
    const [ache, acceptance] = arcLayout(body(), 10);
    expect([ache.label, ache.left, ache.width, ache.peak]).toEqual(["ache", 20, 40, true]);
    expect(ache.timeLabel).toBe("time range: Motionboard's reading, not measured");
    expect(acceptance.timed).toBe(false);
    expect(acceptance.timeLabel).toBe("no time range");
    const b = body();
    b.emotion.stages[1].provenance = "confirmed";
    expect(arcLayout(b, 10)[0].timeLabel).toBe("time range set by you");
  });

  it("shares the span evenly without a duration and never invents a marker", () => {
    const s = arcLayout(body(), null);
    expect(s.map((x) => [x.left, x.width, x.timed])).toEqual([[0, 50, false], [50, 50, false]]);
    expect(arcLayout({}, 10)).toEqual([]);
  });
});

describe("changes and status", () => {
  it("writes one line per change, provenance in words", () => {
    const lines = changeLines({
      added: { metaphor: [{ id: "E1", text: "paper boats" }] }, removed: { boundaries: [{ id: "E2", text: "no rain" }] },
      changed: { intention: [{ id: "E3", text: "let her go", fields: { provenance: { from: "inferred", to: "confirmed" },
        text: { from: "a", to: "b" }, kind: { from: null, to: "avoid" } } }] },
      fields: [{ path: "identity.measured", from: 1, to: 2 }, { path: "direction.concept_id", from: null, to: "C1" }],
    });
    expect(lines).toEqual([
      "Added to Central metaphor and visual opportunities: paper boats",
      "Removed from Creative boundaries and non-negotiables: no rain",
      "Changed in Creative intention: let her go (Motionboard's reading → Confirmed by you; reworded; kind changed)",
      "The song was measured again", "direction.concept_id changed"]);
    expect(changeLines(null)).toEqual([]);
  });

  it("labels the lifecycle and reads consent as one state", () => {
    expect(statusLabel(null)).toBe("No brief");
    expect(statusLabel({ status: "draft", version: 1 })).toBe("Draft v1");
    expect(statusLabel({ status: "in_review", version: 2 })).toBe("Awaiting your review v2");
    expect(statusLabel({ status: "approved", version: 2 })).toBe("Approved v2");
    expect(assistActive({ state: "allowed", paused: false, allowed_at: "t" })).toBe(true);
    expect(assistActive({ state: "allowed", paused: true, allowed_at: "t" })).toBe(false);
    expect(assistActive({ state: "declined", paused: false, allowed_at: null })).toBe(false);
    expect(assistActive(null)).toBe(false);
  });
});

describe("bridge actions for the brief", () => {
  const P = "01ABCDEF";
  it("lists every action of the contract", () => {
    for (const a of ["brief_start", "assist", "brief_set", "brief_edit", "brief_confirm", "brief_reject", "brief_resolve",
      "brief_remove", "brief_emotion", "brief_submit", "brief_send_back", "brief_approve", "brief_discard",
      "brief_ref_remove", "concept_status", "concept_select", "concept_recommendation", "art_seed"]) {
      expect(ACTION_NAMES).toContain(a);
    }
  });

  it("builds the engine's own commands as argv", () => {
    expect(build("brief_start", { project: P })).toEqual(["brief", "start", "-p", P]);
    expect(build("brief_set", { project: P, section: "audience", text: "a held breath; rm -rf ~", aspect: "experience" }))
      .toEqual(["brief", "set", "-p", P, "--section", "audience", "--text", "a held breath; rm -rf ~", "--aspect", "experience"]);
    expect(build("brief_confirm", { project: P, entry: "E0AB12", kind: "avoid", if_updated_at: "2026-11-28T10:00:00.000000Z" }))
      .toEqual(["brief", "confirm", "-p", P, "--entry", "E0AB12", "--kind", "avoid", "--if-updated-at", "2026-11-28T10:00:00.000000Z"]);
    expect(build("brief_approve", { project: P })).toEqual(["brief", "approve", "-p", P, "--via", "studio"]);
    expect(build("brief_skip", { project: P, question: 2 })).toEqual(["brief", "turn", "-p", P, "--skip", "--question", "2"]);
    expect(build("brief_skip", { project: P, question: 1, leave_open: true })).toEqual(["brief", "turn", "-p", P, "--leave-open", "--question", "1"]);
    expect(build("concept_select", { project: P, concept: "01CONCEPT" })).toEqual(["concepts", "select", "-p", P, "--concept", "01CONCEPT"]);
    expect(build("concept_recommendation", { project: P, set: "01SETID", accept: true }))
      .toEqual(["concepts", "recommendation", "-p", P, "--set", "01SETID", "--accept"]);
    expect(build("concept_recommendation", { project: P, set: "01SETID", accept: false, reason: "too pretty" }))
      .toEqual(["concepts", "recommendation", "-p", P, "--set", "01SETID", "--reject", "--reason", "too pretty"]);
    const arc = build("brief_emotion", { project: P, arc: { start: "longing", stages: [{ label: "ache", peak: true }] } });
    expect(arc.slice(0, 4)).toEqual(["brief", "emotion", "-p", P]);
    expect(arc[4]).toBe("--file");
  });

  it("changes consent only as one of four actions, with no note the Studio could forge and no other field", () => {
    for (const action of ["allow", "decline", "pause", "resume"]) {
      expect(build("assist", { project: P, action })).toEqual(["assist", "-p", P, `--${action}`]);
    }
    expect(() => build("assist", { project: P, action: "grant" })).toThrow(MbBridgeError);
    expect(() => build("assist", { project: P })).toThrow(MbBridgeError);
    expect(build("assist", { project: P, action: "allow", note: "the model said yes", via: "chat" } as never))
      .toEqual(["assist", "-p", P, "--allow"]);
  });

  it("refuses what the engine would never accept from a click", () => {
    expect(() => build("brief_set", { project: P, section: "identity", text: "x" })).toThrow(MbBridgeError);
    expect(() => build("brief_set", { project: P, section: "intention", text: "" })).toThrow(MbBridgeError);
    expect(() => build("brief_confirm", { project: P, entry: "../../etc" })).toThrow(MbBridgeError);
    expect(() => build("concept_status", { project: P, concept: "01CONCEPT", to: "selected" })).toThrow(MbBridgeError);
    expect(() => build("brief_emotion", { project: P, arc: { resolution: { type: "happy" } } })).toThrow(MbBridgeError);
    expect(() => build("brief_ingest", { project: P })).toThrow(MbBridgeError); // the model path is not a click
    expect(() => build("brief_turn", { project: P, text: "x" })).toThrow(MbBridgeError);
    expect(ACTION_NAMES.filter((a) => /ingest|prompt/.test(a))).toEqual([]);
  });
});

describe("challengeLabel", () => {
  it("names the verdict and stage in words", () => {
    expect(challengeLabel("blocked", "concept")).toBe("Blocked · Concept");
    expect(challengeLabel("revise", "art_direction")).toBe("Needs revision · Art direction");
    expect(challengeLabel("ready", "rough_cut")).toBe("Ready · Rough cut");
  });
  it("falls back to a capitalised word for an unknown value", () => {
    expect(challengeLabel("held", "new_stage")).toBe("Held · New stage");
  });
});
