// The production read model (Feature 005). Pure functions from rows the engine already stores to what the
// dashboard shows: a status, six stage states, the things that need the creator, and the next action.
// Nothing here is stored and nothing here is guessed: a stage is complete only from an approval row, and missing
// information is "not started", "not used" or "unavailable", never "complete". The Production Home and the Project
// Overview both call these functions, so their counts cannot disagree. See specs/005-production-dashboard/data-model.md.

export type ShotState = "draft" | "plate_requested" | "plate_ready" | "plate_approved" | "clip_queued" | "clip_rendering"
  | "clip_ready" | "clip_approved" | "clip_failed" | "needs_redo";
export type GateStage = "storyboard" | "plates" | "clips" | "final";

export type BriefFacts =
  | { available: false }
  | { available: true; status: "none" | "draft" | "in_review" | "approved"; version: number | null; revision: number | null;
      intention: string[]; experience: string[]; emotion: string[] };

export type ProductionFacts = {
  project: { id: string; title: string; aspect: string; mode: string | null; visual_look: string | null; idea: string;
    segment_start: number | null; segment_end: number | null; created_at: string; updated_at: string };
  artwork: string | null;
  shots: { ord: number; state: ShotState; dirty: boolean; stale: boolean }[];
  approvals: { stage: GateStage; approved_at: string | null }[];
  art: { status: "none" | "draft" | "in_review" | "approved"; version: number | null; approved_at: string | null; required: boolean };
  /** The latest job per shot and kind only. */
  jobs: { ord: number | null; kind: string; state: string; stop_reason: string | null; suggestion: string | null; ended_at: string | null }[];
  plateRequests: { ord: number; state: string }[];
  /** Unresolved critiques whose verdict is revise or blocked; `shots` are the shots their findings name. */
  critiques: { id: string; stage: string; role: string; verdict: "revise" | "blocked"; summary: string; created_at: string;
    shots?: number[] }[];
  delivered: { target_folder: string | null } | null;
  brief: BriefFacts;
};

export type StageName = "brief" | "art" | "storyboard" | "plates" | "clips" | "final";
export type StageState = "not_started" | "in_progress" | "waiting" | "blocked" | "complete" | "not_used" | "unavailable";
export type Stage = { name: StageName; state: StageState; reason: string; href: string };
export type Severity = "error" | "warning" | "info";
export type AttentionItem = { kind: string; severity: Severity; stage: StageName; title: string; reason: string;
  shots: number[]; href: string; action: string };
export type Status = "not_started" | "in_production" | "needs_review" | "blocked" | "completed";
export type Production = { id: string; title: string; artwork: string | null; aspect: string; length_s: number | null;
  mode: string | null; look: string | null; status: Status; statusLine: string; stages: Stage[]; attention: AttentionItem[];
  count: number; next: { label: string; href: string } | null;
  resume: { label: "Resume Production" | "Open Project"; href: string };
  updated_at: string; completed_at: string | null; delivered_to: string | null };
export type Activity = { at: string; text: string; href: string | null };

export const STAGE_ORDER: StageName[] = ["brief", "art", "storyboard", "plates", "clips", "final"];
export const STAGE_LABEL: Record<StageName, string> = { brief: "Brief", art: "Art", storyboard: "Storyboard", plates: "Plates",
  clips: "Clips", final: "Final" };
export const STATE_WORDS: Record<StageState, string> = { not_started: "not started", in_progress: "in progress",
  waiting: "waiting for you", blocked: "blocked", complete: "complete", not_used: "not used", unavailable: "not available" };
export const STATUS_LABEL: Record<Status, string> = { not_started: "Not started", in_production: "In production",
  needs_review: "Needs review", blocked: "Blocked", completed: "Completed" };

const PLATE_DONE: ShotState[] = ["plate_approved", "clip_queued", "clip_rendering", "clip_ready", "clip_approved", "clip_failed"];
const CLIP_KINDS = ["clip", "lipsync"];
const ROLE: Record<string, string> = { director: "Director", production_designer: "Production designer",
  cinematographer: "Cinematographer", editor: "Editor", emotion_editor: "Emotion editor", creator: "Creator",
  creative_developer: "Creative developer" };
export const roleLabel = (role: string) => ROLE[role] ?? role;

export const link = (id: string, view: "overview" | "grid" | "story" | "art", shot?: number) =>
  `/p/${id}?view=${view}${shot ? `&shot=${shot}` : ""}`;

/**
 * Where a critique is read, by the stage it reviews and who wrote it. A creative developer's challenge (Feature
 * 004, stage brief or concept) is shown in the brief workspace's Concepts tab. The crew's reviews (Feature 003)
 * are shown on the shots their findings name: a concept review is a storyboard review, a plate review is read on
 * the plates, a rough cut review belongs to the final stage. Only an art direction review opens the Art view.
 */
export function critiqueTarget(id: string, c: { id: string; stage: string; role: string; shots?: number[] }):
  { stage: StageName; href: string } {
  const shot = c.shots?.length ? Math.min(...c.shots) : undefined;
  if (c.role === "creative_developer" || c.stage === "brief") {
    return { stage: "brief", href: `/p/${id}/brief?tab=concepts&challenge=${encodeURIComponent(c.id)}` };
  }
  switch (c.stage) {
    case "art_direction": return { stage: "art", href: link(id, "art") };
    case "concept": return { stage: "storyboard", href: link(id, "story", shot) };
    case "plate": return { stage: "plates", href: link(id, "grid", shot) };
    case "rough_cut": return { stage: "final", href: shot ? link(id, "grid", shot) : link(id, "overview") };
    default: return { stage: "storyboard", href: link(id, "overview") };
  }
}
const isChallenge = (c: { role: string; stage: string }) => c.role === "creative_developer" || c.stage === "brief";
const plural = (n: number, one: string, many: string) => (n === 1 ? one : many.replace("{n}", String(n)));
const approvedAt = (f: ProductionFacts, s: GateStage) => f.approvals.find((a) => a.stage === s && a.approved_at)?.approved_at ?? null;
/** A job that ended badly: failed, or stopped by the guard (a stop the creator asked for has no reason). */
const bad = (j: ProductionFacts["jobs"][number]) => j.state === "failed" || (j.state === "stopped" && !!j.stop_reason);
const running = (j: ProductionFacts["jobs"][number]) => j.state === "queued" || j.state === "running";

/** Shots whose clip render failed and has not been replaced by a clip. */
function failedShots(f: ProductionFacts): number[] {
  const live = new Map(f.shots.map((s) => [s.ord, s.state]));
  const out = new Set(f.shots.filter((s) => s.state === "clip_failed").map((s) => s.ord));
  for (const j of f.jobs) {
    if (j.ord === null || !CLIP_KINDS.includes(j.kind) || !bad(j)) continue;
    const st = live.get(j.ord);
    if (st && st !== "clip_ready" && st !== "clip_approved") out.add(j.ord);
  }
  return [...out].sort((a, b) => a - b);
}
function failedPlates(f: ProductionFacts): number[] {
  const live = new Map(f.shots.map((s) => [s.ord, s.state]));
  return [...new Set(f.plateRequests.filter((r) => r.state === "failed"
    && ["draft", "plate_requested", "needs_redo"].includes(live.get(r.ord) ?? "")).map((r) => r.ord))].sort((a, b) => a - b);
}
const finishJob = (f: ProductionFacts) => f.jobs.find((j) => j.kind === "finish") ?? null;

export function stages(f: ProductionFacts): Stage[] {
  const id = f.project.id;
  const n = f.shots.length;
  const done = (s: GateStage) => !!approvedAt(f, s);
  const count = (list: ShotState[]) => f.shots.filter((s) => list.includes(s.state)).length;
  const st = (name: StageName, state: StageState, reason: string, href: string): Stage => ({ name, state, reason, href });

  let brief: Stage;
  const b = f.brief;
  if (!b.available) brief = st("brief", "unavailable", "Creative briefs are not available in this version", link(id, "overview"));
  else if (b.status === "none") brief = st("brief", n ? "not_used" : "not_started", n ? "This film went on without a brief" : "No creative brief yet", link(id, "overview"));
  else brief = st("brief", b.status === "approved" ? "complete" : b.status === "in_review" ? "waiting" : "in_progress",
    b.status === "approved" ? `Approved v${b.version}` : b.status === "in_review" ? `v${b.version} waits for your approval` : `Draft v${b.version}`,
    `/p/${id}/brief`);

  const a = f.art;
  const art = a.status === "none" ? st("art", "not_used", "No art direction", link(id, "art"))
    : st("art", a.status === "approved" ? "complete" : a.status === "in_review" ? "waiting" : "in_progress",
      a.status === "approved" ? `Approved v${a.version}` : a.status === "in_review" ? `v${a.version} waits for your approval` : `Draft v${a.version}`,
      link(id, "art"));

  const storyboard = !n ? st("storyboard", "not_started", "No shots yet", link(id, "story"))
    : done("storyboard") ? st("storyboard", "complete", "Approved", link(id, "story"))
    : st("storyboard", "waiting", `${n} shots drafted, ready for your approval`, link(id, "story"));

  const plateDone = count(PLATE_DONE);
  let plates: Stage;
  if (!done("storyboard")) plates = st("plates", "not_started", "Waits for the storyboard", link(id, "grid"));
  else if (done("plates")) plates = st("plates", "complete", "Approved", link(id, "grid"));
  else if (a.required) plates = st("plates", "blocked", "Waits for the art direction to be approved", link(id, "art"));
  else if (failedPlates(f).length) plates = st("plates", "blocked", plural(failedPlates(f).length, "A plate request failed", "{n} plate requests failed"), link(id, "grid", failedPlates(f)[0]));
  else if (count(["plate_ready"])) plates = st("plates", "waiting", plural(count(["plate_ready"]), "1 plate to review", "{n} plates to review"), link(id, "grid"));
  else if (n && plateDone === n) plates = st("plates", "waiting", "Every plate is approved, ready for your approval", link(id, "grid"));
  else if (count(["plate_requested"]) || plateDone) plates = st("plates", "in_progress", `${plateDone} of ${n} plates approved`, link(id, "grid"));
  else plates = st("plates", "not_started", "No plates requested yet", link(id, "grid"));

  const clipDone = count(["clip_approved"]);
  const failed = failedShots(f);
  let clips: Stage;
  if (!done("plates")) clips = st("clips", "not_started", "Waits for the plates", link(id, "grid"));
  else if (done("clips")) clips = st("clips", "complete", "Approved", link(id, "grid"));
  else if (failed.length) clips = st("clips", "blocked", plural(failed.length, `Render failed on shot ${failed[0]}`, "{n} renders failed"), link(id, "grid", failed[0]));
  else if (count(["clip_ready"])) clips = st("clips", "waiting", plural(count(["clip_ready"]), "1 clip to review", "{n} clips to review"), link(id, "grid"));
  else if (n && clipDone === n) clips = st("clips", "waiting", "Every clip is approved, ready for your approval", link(id, "grid"));
  else if (count(["clip_queued", "clip_rendering"]) || clipDone) clips = st("clips", "in_progress", `${clipDone} of ${n} clips approved`, link(id, "grid"));
  else clips = st("clips", "not_started", "No clips rendered yet", link(id, "grid"));

  const fin = finishJob(f);
  let final: Stage;
  if (!done("clips")) final = st("final", "not_started", "Waits for the clips", link(id, "grid"));
  else if (done("final")) final = st("final", "complete", "Approved", link(id, "grid"));
  else if (fin && bad(fin)) final = st("final", "blocked", "Finishing the video failed", link(id, "overview"));
  else if (fin && running(fin)) final = st("final", "in_progress", "Finishing the video", link(id, "overview"));
  else final = st("final", "waiting", fin?.state === "done" ? "The final cut is ready for your approval" : "Ready to finish the video", link(id, "overview"));

  return [brief, art, storyboard, plates, clips, final];
}

const SEV: Record<Severity, number> = { error: 0, warning: 1, info: 2 };

export function attention(f: ProductionFacts): AttentionItem[] {
  const id = f.project.id;
  const sg = stages(f);
  const state = (n: StageName) => sg.find((s) => s.name === n)!.state;
  const of = (states: ShotState[]) => f.shots.filter((s) => states.includes(s.state)).map((s) => s.ord).sort((a, b) => a - b);
  const out: AttentionItem[] = [];
  const add = (kind: string, severity: Severity, stage: StageName, title: string, reason: string, shots: number[], href: string, action: string) =>
    out.push({ kind, severity, stage, title, reason, shots, href, action });

  const failed = failedShots(f);
  if (failed.length) {
    const job = f.jobs.find((j) => j.ord === failed[0] && CLIP_KINDS.includes(j.kind) && bad(j));
    add("render_failed", "error", "clips", plural(failed.length, `Render failed on shot ${failed[0]}`, "{n} renders failed"),
      [job?.stop_reason, job?.suggestion].filter(Boolean).join(". ") || "The render did not finish.",
      failed, link(id, "grid", failed[0]), plural(failed.length, `Rerun shot ${failed[0]}`, "Rerun the failed renders"));
  }
  const fin = finishJob(f);
  if (fin && bad(fin) && state("final") === "blocked") {
    add("finish_failed", "error", "final", "Finishing the video failed",
      [fin.stop_reason, fin.suggestion].filter(Boolean).join(". ") || "The finishing pass did not complete.", [], link(id, "overview"), "Finish the video again");
  }
  const fp = failedPlates(f);
  if (fp.length) {
    add("plate_failed", "error", "plates", plural(fp.length, `Plate request failed for shot ${fp[0]}`, "{n} plate requests failed"),
      "The image source did not return a plate.", fp, link(id, "grid", fp[0]), plural(fp.length, `Request the plate for shot ${fp[0]} again`, "Request the failed plates again"));
  }
  for (const c of f.critiques.filter((x) => x.verdict === "blocked")) {
    const t = critiqueTarget(id, c);
    add("critique_blocked", "error", t.stage, `Blocked: ${roleLabel(c.role)} ${isChallenge(c) ? "challenge" : "review"}`,
      c.summary || "A review says this cannot work as it stands.", c.shots ?? [], t.href,
      isChallenge(c) ? "Read the challenge" : "Read the blocking review");
  }
  if (f.art.required && state("storyboard") === "complete") {
    add("art_required", "error", "art", "Plates wait for the art direction",
      "This film has a full Art Direction Bible that is not approved yet.", [], link(id, "art"), "Approve the art direction");
  }
  if (f.brief.available && f.brief.status === "in_review") {
    add("brief_review", "warning", "brief", "The creative brief waits for your approval", `Version ${f.brief.version} is in review.`, [], `/p/${id}/brief`, "Review the creative brief");
  }
  if (f.art.status === "in_review") {
    add("art_review", "warning", "art", `Art direction v${f.art.version} waits for your approval`, "It was sent for review.", [], link(id, "art"), "Review the art direction");
  }
  if (state("storyboard") === "waiting") {
    add("gate_ready", "warning", "storyboard", "The storyboard is ready for your approval", "Nothing is generated until you approve it.", [], link(id, "story"), "Review the storyboard");
  }
  const pr = of(["plate_ready"]);
  if (pr.length) add("plates_review", "warning", "plates", plural(pr.length, "1 plate to review", "{n} plates to review"), "Approve or reject each plate.", pr, link(id, "grid", pr[0]), "Review plates");
  const cr = of(["clip_ready"]);
  if (cr.length) add("clips_review", "warning", "clips", plural(cr.length, "1 clip to review", "{n} clips to review"), "Approve or reject each clip.", cr, link(id, "grid", cr[0]), "Review clips");
  const redo = f.shots.filter((s) => (s.state === "needs_redo" || s.dirty) && !failed.includes(s.ord)).map((s) => s.ord).sort((a, b) => a - b);
  if (redo.length) {
    add("needs_redo", "warning", "plates", plural(redo.length, `Shot ${redo[0]} needs a redo`, "{n} shots need a redo"),
      "The shot changed after its plate or clip was made.", redo, link(id, "grid", redo[0]), plural(redo.length, `Redo shot ${redo[0]}`, "Redo the changed shots"));
  }
  const stale = f.shots.filter((s) => s.stale && !redo.includes(s.ord) && !failed.includes(s.ord)).map((s) => s.ord).sort((a, b) => a - b);
  if (stale.length) {
    add("direction_changed", "warning", "plates", plural(stale.length, `Shot ${stale[0]} was made under an earlier direction`, "{n} shots were made under an earlier direction"),
      "The approved art direction changed after these were made.", stale, link(id, "grid", stale[0]), "Check shots against the new direction");
  }
  for (const c of f.critiques.filter((x) => x.verdict === "revise")) {
    const t = critiqueTarget(id, c);
    add("critique_revise", "warning", t.stage, `${roleLabel(c.role)} suggests changes`,
      c.summary || "A review suggests changes.", c.shots ?? [], t.href, isChallenge(c) ? "Read the challenge" : "Read the review");
  }
  for (const name of ["plates", "clips"] as const) {
    const s = sg.find((x) => x.name === name)!;
    if (s.state === "waiting" && /ready for your approval/.test(s.reason)) {
      add("gate_ready", "warning", name, `${STAGE_LABEL[name]} are ready for your approval`, s.reason + ".", [], link(id, "overview"), `Approve the ${name}`);
    }
  }
  if (state("final") === "waiting") {
    const cut = fin?.state === "done";
    add(cut ? "gate_ready" : "finish_ready", "warning", "final", cut ? "The final cut is ready for your approval" : "Ready to finish the video",
      cut ? "Watch it, then approve the final stage." : "Every clip is approved.", [], link(id, "overview"), cut ? "Approve the final cut" : "Finish the video");
  }
  const active = f.jobs.filter(running);
  if (active.length) {
    const what = active.every((j) => j.kind === "finish") ? "Finishing the video" : plural(active.length, "Rendering 1 clip", "Rendering {n} clips");
    add("rendering", "info", active.every((j) => j.kind === "finish") ? "final" : "clips", what, "Runs in the background under the memory guard.", [], link(id, "grid"), "Watch the render");
  }
  return out.map((x, i) => ({ x, i })).sort((p, q) => SEV[p.x.severity] - SEV[q.x.severity]
    || STAGE_ORDER.indexOf(p.x.stage) - STAGE_ORDER.indexOf(q.x.stage) || p.i - q.i).map((p) => p.x);
}

export function production(f: ProductionFacts): Production {
  const id = f.project.id;
  const sg = stages(f);
  const items = attention(f);
  const errors = items.filter((i) => i.severity === "error").length;
  const warnings = items.filter((i) => i.severity === "warning").length;
  const completed_at = approvedAt(f, "final");
  const started = f.shots.length > 0 || sg.some((s) => (s.name === "brief" || s.name === "art") && ["in_progress", "waiting", "complete"].includes(s.state));
  const status: Status = completed_at ? "completed" : errors ? "blocked" : !started ? "not_started" : warnings ? "needs_review" : "in_production";
  const first = items.find((i) => i.severity !== "info") ?? null;
  const working = sg.find((s) => s.state === "in_progress");
  const next = completed_at ? null
    : first ? { label: first.action, href: first.href }
    : !started ? { label: "Draft the storyboard", href: link(id, "overview") }
    : working ? { label: `Continue the ${STAGE_LABEL[working.name].toLowerCase()}`, href: working.href } : null;
  const info = items.find((i) => i.severity === "info");
  const statusLine = completed_at ? (f.delivered?.target_folder ? "Completed and delivered" : "Completed")
    : first ? first.title : info ? info.title : working ? working.reason : !started ? "No storyboard yet" : "Nothing needs you right now";
  const { segment_start: s0, segment_end: s1 } = f.project;
  return {
    id, title: f.project.title, artwork: f.artwork, aspect: f.project.aspect,
    length_s: s0 !== null && s1 !== null && s1 > s0 ? s1 - s0 : null,
    mode: f.project.mode, look: f.project.visual_look, status, statusLine, stages: sg, attention: items,
    count: completed_at ? 0 : errors + warnings, next,
    resume: completed_at ? { label: "Open Project", href: link(id, "overview") }
      : { label: "Resume Production", href: next?.href ?? link(id, "overview") },
    updated_at: f.project.updated_at, completed_at, delivered_to: f.delivered?.target_folder ?? null,
  };
}

export type ActivityFacts = {
  project: { id: string; created_at: string };
  approvals: { stage: string; approved_at: string | null }[];
  art: { version: number; created_at: string; approved_at: string | null }[];
  notes: { at: string; decision: string; kind: string; ord: number }[];
  jobs: { ended_at: string | null; state: string; kind: string; ord: number | null }[];
  critiques: { id: string; stage: string; created_at: string; role: string; verdict: string; shots?: number[] }[];
};

/** Recent activity from rows that carry their own meaning and timestamp. Nothing is inferred. */
export function activity(a: ActivityFacts, limit = 10): Activity[] {
  const id = a.project.id;
  const out: Activity[] = [{ at: a.project.created_at, text: "Project created", href: null }];
  for (const x of a.approvals) if (x.approved_at) out.push({ at: x.approved_at, text: `${STAGE_LABEL[x.stage as StageName] ?? x.stage} approved`, href: link(id, "overview") });
  for (const v of a.art) {
    out.push({ at: v.created_at, text: `Art direction v${v.version} drafted`, href: link(id, "art") });
    if (v.approved_at) out.push({ at: v.approved_at, text: `Art direction v${v.version} approved`, href: link(id, "art") });
  }
  const word: Record<string, string> = { approve: "approved", reject: "rejected", comment: "commented on" };
  for (const n of a.notes) {
    const k = n.kind === "clip" ? "Clip" : "Plate";
    out.push({ at: n.at, text: n.decision === "comment" ? `Note on the ${k.toLowerCase()} of shot ${n.ord}` : `${k} ${word[n.decision] ?? n.decision} on shot ${n.ord}`, href: link(id, "grid", n.ord) });
  }
  for (const j of a.jobs) {
    if (!j.ended_at || !["done", "failed", "stopped"].includes(j.state)) continue;
    const what = j.kind === "finish" ? "Final video" : j.kind === "plate" ? "Plate" : j.kind === "vocals" ? "Vocal track" : "Clip";
    const where = j.ord !== null ? ` for shot ${j.ord}` : "";
    out.push({ at: j.ended_at, text: j.state === "done" ? `${what} rendered${where}` : j.state === "failed" ? `${what} render failed${where}` : `${what} render stopped${where}`,
      href: j.ord !== null ? link(id, "grid", j.ord) : link(id, "overview") });
  }
  for (const c of a.critiques) {
    out.push({ at: c.created_at, text: `${roleLabel(c.role)} ${isChallenge(c) ? "challenge" : "review"}: ${c.verdict}`,
      href: critiqueTarget(id, c).href });
  }
  return out.filter((e) => !!e.at).sort((p, q) => (p.at < q.at ? 1 : p.at > q.at ? -1 : 0)).slice(0, limit);
}

/** m:ss for a length in seconds. */
export const mss = (s: number | null) => (s === null ? null : `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`);

/** "2 days ago" from an ISO time; the exact time is shown on hover by the caller. */
export function ago(iso: string | null, now = Date.now()): string {
  if (!iso) return "";
  const d = Math.max(0, now - Date.parse(iso));
  if (Number.isNaN(d)) return "";
  const m = Math.floor(d / 60_000);
  if (m < 1) return "just now";
  if (m < 60) return `${m} min ago`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h} h ago`;
  const days = Math.floor(h / 24);
  return days === 1 ? "1 day ago" : `${days} days ago`;
}
