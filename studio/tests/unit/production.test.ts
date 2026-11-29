// T003: the production read model. Every expectation here is worked out by hand from the facts given.
import { describe, expect, it } from "vitest";
import { activity, ago, attention, critiqueTarget, mss, production, roleLabel, stages, type ProductionFacts, type ShotState, type StageName } from "@/lib/production";

const T = "2026-11-28T10:00:00.000000Z";
const shots = (...states: ShotState[]) => states.map((state, i) => ({ ord: i + 1, state, dirty: false, stale: false }));
const ok = (...names: ("storyboard" | "plates" | "clips" | "final")[]) => names.map((stage) => ({ stage, approved_at: T }));
function facts(over: Partial<ProductionFacts> = {}): ProductionFacts {
  return {
    project: { id: "P1", title: "Almost Yours", aspect: "9:16", mode: "two-lovers", visual_look: "origami", idea: "",
      segment_start: 134, segment_end: 199, created_at: T, updated_at: T },
    artwork: null, shots: [], approvals: [], art: { status: "none", version: null, approved_at: null, required: false },
    jobs: [], plateRequests: [], critiques: [], delivered: null, brief: { available: false }, ...over,
  };
}
const states = (f: ProductionFacts) => Object.fromEntries(stages(f).map((s) => [s.name, s.state])) as Record<StageName, string>;
const kinds = (f: ProductionFacts) => attention(f).map((a) => `${a.severity}:${a.kind}`);
const job = (ord: number | null, kind: string, state: string, stop_reason: string | null = null) =>
  ({ ord, kind, state, stop_reason, suggestion: null, ended_at: T });

describe("stages", () => {
  it("a new project: nothing started, nothing complete, the brief not available", () => {
    expect(states(facts())).toEqual({ brief: "unavailable", art: "not_used", storyboard: "not_started", plates: "not_started",
      clips: "not_started", final: "not_started" });
  });

  it("a drafted board waits for approval, and plates do not start before it", () => {
    const f = facts({ shots: shots("draft", "draft") });
    expect(states(f)).toMatchObject({ storyboard: "waiting", plates: "not_started" });
  });

  it("approved shots alone never complete a stage: only the approval row does", () => {
    const f = facts({ shots: shots("plate_approved", "plate_approved"), approvals: ok("storyboard") });
    expect(states(f).plates).toBe("waiting");
    expect(stages(f).find((s) => s.name === "plates")!.reason).toBe("Every plate is approved, ready for your approval");
    expect(states(facts({ ...f, approvals: ok("storyboard", "plates") })).plates).toBe("complete");
    // an approval row without a time is a revoked approval
    expect(states(facts({ ...f, approvals: [...ok("storyboard"), { stage: "plates", approved_at: null }] })).plates).toBe("waiting");
  });

  it("plates: requested, to review, blocked by the art direction or a failed request", () => {
    const base = { approvals: ok("storyboard") };
    expect(states(facts({ ...base, shots: shots("draft", "draft") })).plates).toBe("not_started");
    expect(states(facts({ ...base, shots: shots("plate_requested", "draft") })).plates).toBe("in_progress");
    expect(states(facts({ ...base, shots: shots("plate_approved", "draft") })).plates).toBe("in_progress");
    expect(states(facts({ ...base, shots: shots("plate_ready", "plate_approved") })).plates).toBe("waiting");
    expect(states(facts({ ...base, shots: shots("plate_ready"), art: { status: "draft", version: 1, approved_at: null, required: true } })).plates).toBe("blocked");
    expect(states(facts({ ...base, shots: shots("plate_requested"), plateRequests: [{ ord: 1, state: "failed" }] })).plates).toBe("blocked");
    // a failed request that was later satisfied is not a block
    expect(states(facts({ ...base, shots: shots("plate_ready"), plateRequests: [{ ord: 1, state: "failed" }] })).plates).toBe("waiting");
  });

  it("clips: rendering, to review, blocked by a failed or guard-stopped render", () => {
    const base = { approvals: ok("storyboard", "plates") };
    expect(states(facts({ ...base, shots: shots("plate_approved") })).clips).toBe("not_started");
    expect(states(facts({ ...base, shots: shots("clip_rendering", "clip_queued") })).clips).toBe("in_progress");
    expect(states(facts({ ...base, shots: shots("clip_ready", "clip_approved") })).clips).toBe("waiting");
    expect(states(facts({ ...base, shots: shots("clip_approved", "clip_approved") })).clips).toBe("waiting");
    expect(states(facts({ ...base, shots: shots("clip_failed", "clip_approved") })).clips).toBe("blocked");
    expect(states(facts({ ...base, shots: shots("clip_queued"), jobs: [job(1, "clip", "stopped", "free memory fell below the limit")] })).clips).toBe("blocked");
    // stopped by the creator (no reason) is not a failure, and a failure replaced by a clip is over
    expect(states(facts({ ...base, shots: shots("clip_queued"), jobs: [job(1, "clip", "stopped")] })).clips).toBe("in_progress");
    expect(states(facts({ ...base, shots: shots("clip_ready"), jobs: [job(1, "clip", "failed")] })).clips).toBe("waiting");
  });

  it("final: finish, then approve", () => {
    const base = { shots: shots("clip_approved"), approvals: ok("storyboard", "plates", "clips") };
    expect(stages(facts(base)).at(-1)).toMatchObject({ state: "waiting", reason: "Ready to finish the video" });
    expect(states(facts({ ...base, jobs: [job(null, "finish", "running")] })).final).toBe("in_progress");
    expect(states(facts({ ...base, jobs: [job(null, "finish", "failed")] })).final).toBe("blocked");
    expect(stages(facts({ ...base, jobs: [job(null, "finish", "done")] })).at(-1)!.reason).toBe("The final cut is ready for your approval");
    expect(states(facts({ ...base, approvals: ok("storyboard", "plates", "clips", "final") })).final).toBe("complete");
  });

  it("art direction and brief take their own states and are never complete by default", () => {
    expect(states(facts({ art: { status: "in_review", version: 2, approved_at: null, required: false } })).art).toBe("waiting");
    expect(states(facts({ art: { status: "approved", version: 2, approved_at: T, required: false } })).art).toBe("complete");
    const none = { available: true as const, status: "none" as const, version: null, revision: null, intention: [], experience: [], emotion: [] };
    expect(states(facts({ brief: none })).brief).toBe("not_started");
    expect(states(facts({ brief: none, shots: shots("draft") })).brief).toBe("not_used");
    expect(states(facts({ brief: { ...none, status: "draft", version: 1 } })).brief).toBe("in_progress");
    expect(states(facts({ brief: { ...none, status: "approved", version: 1 } })).brief).toBe("complete");
  });

  it("every stage links to an existing view", () => {
    expect(stages(facts({ shots: shots("draft") })).map((s) => s.href)).toEqual(["/p/P1?view=overview", "/p/P1?view=art",
      "/p/P1?view=story", "/p/P1?view=grid", "/p/P1?view=grid", "/p/P1?view=grid"]);
  });
});

describe("attention", () => {
  it("nothing for a new project, and nothing for a completed one", () => {
    expect(attention(facts())).toEqual([]);
    const done = facts({ shots: shots("clip_approved"), approvals: ok("storyboard", "plates", "clips", "final") });
    expect(attention(done)).toEqual([]);
    expect(production(done)).toMatchObject({ status: "completed", count: 0, next: null,
      resume: { label: "Open Project", href: "/p/P1?view=overview" }, completed_at: T });
  });

  it("errors first, then warnings, then information; within a severity, earlier stage first", () => {
    const f = facts({
      shots: [{ ord: 1, state: "clip_failed", dirty: false, stale: false }, { ord: 2, state: "clip_ready", dirty: false, stale: false },
        { ord: 3, state: "clip_rendering", dirty: false, stale: false }, { ord: 4, state: "clip_ready", dirty: false, stale: false }],
      approvals: ok("storyboard", "plates"), art: { status: "in_review", version: 2, approved_at: null, required: false },
      jobs: [job(1, "clip", "failed", "out of memory"), job(3, "clip", "running")],
      critiques: [{ id: "c1", stage: "art_direction", role: "production_designer", verdict: "blocked", summary: "Two palettes fight.", created_at: T }],
    });
    expect(kinds(f)).toEqual(["error:critique_blocked", "error:render_failed", "warning:art_review", "warning:clips_review", "info:rendering"]);
    const [crit, fail, , review] = attention(f);
    expect(crit).toMatchObject({ title: "Blocked: Production designer review", reason: "Two palettes fight.", href: "/p/P1?view=art" });
    expect(fail).toMatchObject({ title: "Render failed on shot 1", reason: "out of memory", shots: [1], href: "/p/P1?view=grid&shot=1", action: "Rerun shot 1" });
    expect(review).toMatchObject({ title: "2 clips to review", shots: [2, 4], href: "/p/P1?view=grid&shot=2" });
    const p = production(f);
    expect(p.status).toBe("blocked");
    expect(p.count).toBe(4); // two errors and two warnings; the running render is information and is not counted
    expect(p.next).toEqual({ label: "Read the blocking review", href: "/p/P1?view=art" });
    expect(p.resume).toEqual({ label: "Resume Production", href: "/p/P1?view=art" });
  });

  it("groups one kind on many shots into one item and links to the first shot", () => {
    const f = facts({ shots: shots("plate_ready", "plate_approved", "plate_ready", "plate_ready"), approvals: ok("storyboard") });
    const a = attention(f);
    expect(a).toHaveLength(1);
    expect(a[0]).toMatchObject({ kind: "plates_review", severity: "warning", title: "3 plates to review", shots: [1, 3, 4],
      href: "/p/P1?view=grid&shot=1", action: "Review plates" });
    expect(production(f)).toMatchObject({ status: "needs_review", count: 1, statusLine: "3 plates to review" });
  });

  it("does not count one shot twice", () => {
    const f = facts({ approvals: ok("storyboard", "plates"),
      shots: [{ ord: 1, state: "clip_failed", dirty: true, stale: true }, { ord: 2, state: "needs_redo", dirty: true, stale: true },
        { ord: 3, state: "clip_approved", dirty: false, stale: true }] });
    expect(attention(f).map((a) => [a.kind, a.shots])).toEqual([["render_failed", [1]], ["needs_redo", [2]], ["direction_changed", [3]]]);
  });

  it("a stage that only lacks its approval asks for it, on the Overview where the gate bar is", () => {
    const sb = attention(facts({ shots: shots("draft") }));
    expect(sb.map((a) => [a.kind, a.stage, a.href, a.action])).toEqual([["gate_ready", "storyboard", "/p/P1?view=story", "Review the storyboard"]]);
    const pl = attention(facts({ shots: shots("plate_approved"), approvals: ok("storyboard") }));
    expect(pl[0]).toMatchObject({ kind: "gate_ready", stage: "plates", title: "Plates are ready for your approval", href: "/p/P1?view=overview" });
    const fin = attention(facts({ shots: shots("clip_approved"), approvals: ok("storyboard", "plates", "clips") }));
    expect(fin[0]).toMatchObject({ kind: "finish_ready", action: "Finish the video" });
  });

  it("plates waiting on a required art direction is an error that opens the Art view", () => {
    const f = facts({ shots: shots("draft"), approvals: ok("storyboard"), art: { status: "draft", version: 1, approved_at: null, required: true } });
    expect(attention(f)[0]).toMatchObject({ kind: "art_required", severity: "error", href: "/p/P1?view=art", action: "Approve the art direction" });
    // before the storyboard is approved the plates are not waiting on anything yet
    expect(kinds(facts({ ...f, approvals: [] }))).toEqual(["warning:gate_ready"]);
  });

  it("the guard's stored reason and suggestion are the reason shown", () => {
    const f = facts({ shots: shots("clip_queued"), approvals: ok("storyboard", "plates"),
      jobs: [{ ord: 1, kind: "clip", state: "stopped", stop_reason: "free memory fell below 8%", suggestion: "render at 480x864", ended_at: T }] });
    expect(attention(f)[0].reason).toBe("free memory fell below 8%. render at 480x864");
  });

  it("information never raises the counter or the status", () => {
    const f = facts({ shots: shots("clip_rendering"), approvals: ok("storyboard", "plates"), jobs: [job(1, "clip", "running")] });
    expect(kinds(f)).toEqual(["info:rendering"]);
    expect(production(f)).toMatchObject({ status: "in_production", count: 0, statusLine: "Rendering 1 clip",
      next: { label: "Continue the clips", href: "/p/P1?view=grid" } });
  });

  it("a brief in review is a warning only when briefs exist", () => {
    const brief = { available: true as const, status: "in_review" as const, version: 1, revision: null, intention: [], experience: [], emotion: [] };
    expect(kinds(facts({ brief }))).toEqual(["warning:brief_review"]);
    expect(production(facts({ brief })).status).toBe("needs_review");
  });
});

describe("production", () => {
  it("identity comes from the project row, and length only when the segment is known", () => {
    expect(production(facts())).toMatchObject({ id: "P1", title: "Almost Yours", aspect: "9:16", length_s: 65, mode: "two-lovers",
      status: "not_started", statusLine: "No storyboard yet", count: 0, next: { label: "Draft the storyboard", href: "/p/P1?view=overview" } });
    const p = facts();
    p.project.segment_end = null;
    expect(production(p).length_s).toBeNull();
    expect(mss(65)).toBe("1:05");
    expect(mss(null)).toBeNull();
  });

  it("status precedence: completed, blocked, not started, needs review, in production", () => {
    const st = (f: ProductionFacts) => production(f).status;
    expect(st(facts())).toBe("not_started");
    expect(st(facts({ shots: shots("draft") }))).toBe("needs_review");
    expect(st(facts({ shots: shots("plate_requested"), approvals: ok("storyboard") }))).toBe("in_production");
    expect(st(facts({ shots: shots("clip_failed"), approvals: ok("storyboard", "plates") }))).toBe("blocked");
    expect(st(facts({ shots: shots("clip_failed"), approvals: ok("storyboard", "plates", "clips", "final") }))).toBe("completed");
  });

  it("the count is exactly the errors and warnings of the list", () => {
    for (const f of [facts(), facts({ shots: shots("draft") }), facts({ shots: shots("plate_ready", "plate_ready"), approvals: ok("storyboard") }),
      facts({ shots: shots("clip_failed", "clip_ready"), approvals: ok("storyboard", "plates"), jobs: [job(1, "clip", "failed")] })]) {
      const p = production(f);
      expect(p.count).toBe(p.attention.filter((a) => a.severity !== "info").length);
      if (p.attention.length && p.status !== "completed") expect(p.next).toEqual({ label: p.attention[0].action, href: p.attention[0].href });
    }
  });

  it("a delivered film says so, from the delivery row", () => {
    const f = facts({ shots: shots("clip_approved"), approvals: ok("storyboard", "plates", "clips", "final"), delivered: { target_folder: "/tmp/out" } });
    expect(production(f)).toMatchObject({ statusLine: "Completed and delivered", delivered_to: "/tmp/out" });
  });
});

describe("activity", () => {
  it("lists stored events newest first, capped, with nothing invented", () => {
    const a = activity({ project: { id: "P1", created_at: "2026-11-20T09:00:00Z" },
      approvals: [{ stage: "storyboard", approved_at: "2026-11-21T09:00:00Z" }, { stage: "plates", approved_at: null }],
      art: [{ version: 1, created_at: "2026-11-22T09:00:00Z", approved_at: "2026-11-23T09:00:00Z" }],
      notes: [{ at: "2026-11-24T09:00:00Z", decision: "reject", kind: "plate", ord: 4 }],
      jobs: [{ ended_at: "2026-11-25T09:00:00Z", state: "failed", kind: "clip", ord: 3 }, { ended_at: null, state: "running", kind: "clip", ord: 2 }],
      critiques: [{ id: "k1", stage: "rough_cut", created_at: "2026-11-26T09:00:00Z", role: "editor", verdict: "revise", shots: [5, 2] }] });
    expect(a.map((e) => e.text)).toEqual(["Editor review: revise", "Clip render failed for shot 3", "Plate rejected on shot 4",
      "Art direction v1 approved", "Art direction v1 drafted", "Storyboard approved", "Project created"]);
    expect(a[0].href).toBe("/p/P1?view=grid&shot=2"); // a rough cut review opens the first shot it names
    expect(a[1].href).toBe("/p/P1?view=grid&shot=3");
    expect(activity({ project: { id: "P1", created_at: T }, approvals: [], art: [], notes: [], jobs: [], critiques: [] })).toHaveLength(1);
    const many = Array.from({ length: 30 }, (_, i) => ({ at: `2026-11-27T10:${String(i).padStart(2, "0")}:00Z`, decision: "approve", kind: "clip", ord: i + 1 }));
    expect(activity({ project: { id: "P1", created_at: T }, approvals: [], art: [], notes: many, jobs: [], critiques: [] })).toHaveLength(10);
  });

  it("relative time is plain", () => {
    const now = Date.parse("2026-11-28T12:00:00Z");
    expect([ago("2026-11-28T11:59:40Z", now), ago("2026-11-28T11:15:00Z", now), ago("2026-11-28T08:00:00Z", now),
      ago("2026-11-27T08:00:00Z", now), ago("2026-11-20T08:00:00Z", now), ago(null, now), ago("nonsense", now)])
      .toEqual(["just now", "45 min ago", "4 h ago", "1 day ago", "8 days ago", "", ""]);
  });
});

describe("critiques open where they are read (post-merge review, issue 2)", () => {
  type C = ProductionFacts["critiques"][number];
  const crit = (over: Partial<C>): C => ({ id: "K1", stage: "brief", role: "creative_developer", verdict: "revise",
    summary: "The ending is safe.", created_at: T, ...over });

  it.each([
    // Feature 004: a creative developer's challenge is read in the brief workspace's Concepts tab
    [{ stage: "brief", role: "creative_developer" }, "brief", "/p/P1/brief?tab=concepts&challenge=K1"],
    [{ stage: "concept", role: "creative_developer" }, "brief", "/p/P1/brief?tab=concepts&challenge=K1"],
    // Feature 003: the crew's reviews are read on the shots their findings name
    [{ stage: "concept", role: "director", shots: [4, 2] }, "storyboard", "/p/P1?view=story&shot=2"],
    [{ stage: "concept", role: "emotion_editor" }, "storyboard", "/p/P1?view=story"],
    [{ stage: "plate", role: "cinematographer", shots: [3] }, "plates", "/p/P1?view=grid&shot=3"],
    [{ stage: "plate", role: "cinematographer" }, "plates", "/p/P1?view=grid"],
    [{ stage: "rough_cut", role: "editor", shots: [7] }, "final", "/p/P1?view=grid&shot=7"],
    [{ stage: "rough_cut", role: "editor" }, "final", "/p/P1?view=overview"],
    [{ stage: "art_direction", role: "production_designer" }, "art", "/p/P1?view=art"],
  ] as [Partial<C>, StageName, string][])("%o goes to %s at %s", (over, stage, href) => {
    expect(critiqueTarget("P1", crit(over))).toEqual({ stage, href });
    for (const verdict of ["revise", "blocked"] as const) {
      const [item] = attention(facts({ critiques: [crit({ ...over, verdict })] }));
      expect(item).toMatchObject({ stage, href, kind: verdict === "blocked" ? "critique_blocked" : "critique_revise",
        severity: verdict === "blocked" ? "error" : "warning", shots: over.shots ?? [] });
    }
  });

  it("names a creative developer's challenge as a challenge, with its own label", () => {
    expect(roleLabel("creative_developer")).toBe("Creative developer");
    const [blocked] = attention(facts({ critiques: [crit({ verdict: "blocked", summary: "It cannot end here." })] }));
    expect(blocked).toMatchObject({ title: "Blocked: Creative developer challenge", reason: "It cannot end here.",
      action: "Read the challenge" });
    const [revise] = attention(facts({ critiques: [crit({ stage: "concept" })] }));
    expect(revise).toMatchObject({ title: "Creative developer suggests changes", action: "Read the challenge" });
    const [crew] = attention(facts({ critiques: [crit({ stage: "plate", role: "cinematographer", verdict: "blocked" })] }));
    expect(crew).toMatchObject({ title: "Blocked: Cinematographer review", action: "Read the blocking review" });
  });

  it("activity links a challenge to the brief workspace, not the Art view", () => {
    const a = activity({ project: { id: "P1", created_at: "2026-11-20T09:00:00Z" }, approvals: [], art: [], notes: [], jobs: [],
      critiques: [{ id: "K9", stage: "brief", role: "creative_developer", created_at: "2026-11-21T09:00:00Z", verdict: "revise" }] });
    expect(a[0]).toEqual({ at: "2026-11-21T09:00:00Z", text: "Creative developer challenge: revise",
      href: "/p/P1/brief?tab=concepts&challenge=K9" });
  });
});
