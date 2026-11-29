// Read models for the UI. Plain SQL against the shared database; shapes are what the client renders.
import "server-only";
import fs from "node:fs";
import path from "node:path";
import { parseJson, raw } from "./db";
import { activity, production, type ActivityFacts, type BriefFacts, type GateStage, type ProductionFacts, type ShotState } from "./production";

const sibling = (p: string | null, ext: string) => {
  if (!p || !/\.mp4$/i.test(p)) return null;
  const q = path.join(path.dirname(p), ".previews", path.basename(p).replace(/\.mp4$/i, ext));
  return fs.existsSync(q) ? q : null;
};

/** At most `n` evenly spaced samples of a measured curve. Values are not changed. */
const thin = (v: number[], n: number) =>
  v.length <= n ? v : Array.from({ length: n }, (_, i) => v[Math.floor((i * (v.length - 1)) / (n - 1))]);

export type ShotRow = {
  id: string; ord: number; start: number; end: number; frames: number; lyric: string; visual: string;
  action: string; camera: string; has_figure: number; lip_sync: number; plate_prompt: string; motion_prompt: string;
  state: string; dirty: number; updated_at: string; creative: string;
  plate_base: string | null; motion_base: string | null; plate_authored: number; motion_authored: number;
};

// The Production Dashboard's list: every project as the production read model sees it (lib/production.ts).
export function productions() {
  const db = raw();
  const facts = gather(db, null);
  return { projects: facts.map((f) => production(f)), brief_available: hasBriefs(db) };
}

export function board(projectId: string) {
  const db = raw();
  const project = db.prepare("SELECT * FROM project WHERE id = ? OR id LIKE ?").get(projectId, `%${projectId}`) as
    Record<string, unknown> | undefined;
  if (!project) return null;
  const pid = project.id as string;
  const analysis = db.prepare("SELECT * FROM song_analysis WHERE project_id = ?").get(pid) as
    Record<string, string | number | null> | undefined;
  const shots = db.prepare("SELECT * FROM shot WHERE project_id = ? ORDER BY ord").all(pid) as ShotRow[];
  const assets = db.prepare(
    `SELECT a.* FROM asset_version a JOIN shot s ON s.id = a.shot_id WHERE s.project_id = ? ORDER BY a.created_at`,
  ).all(pid) as { id: string; shot_id: string; kind: string; path: string | null; text: string | null;
    source: string; cost_usd: number; active: number; created_at: string }[];
  const notes = db.prepare(
    `SELECT n.* FROM review_note n JOIN asset_version a ON a.id = n.asset_version_id JOIN shot s ON s.id = a.shot_id
     WHERE s.project_id = ? ORDER BY n.at`,
  ).all(pid) as { id: string; asset_version_id: string; decision: string; text: string; at: string }[];
  const characters = db.prepare("SELECT * FROM character WHERE project_id = ? ORDER BY name").all(pid) as
    { id: string; name: string; reference_image: string | null; style_line: string }[];
  const references = db.prepare(
    `SELECT r.* FROM character_reference r JOIN character c ON c.id = r.character_id WHERE c.project_id = ?
     ORDER BY r.is_primary DESC, r.ord, r.created_at`,
  ).all(pid) as { id: string; character_id: string; path: string; purpose: string; description: string;
    is_primary: number; ord: number }[];
  const versions = db.prepare("SELECT * FROM art_direction WHERE project_id = ? ORDER BY version").all(pid) as ArtRow[];
  const briefs = db.prepare("SELECT * FROM creative_brief WHERE project_id = ? ORDER BY version").all(pid) as BriefRow[];
  const assist = db.prepare("SELECT * FROM project_assist WHERE project_id = ?").get(pid) as
    { assist: string; paused: number; allowed_at: string | null } | undefined;
  const turns = (db.prepare("SELECT * FROM brief_turn WHERE project_id = ? ORDER BY seq").all(pid) as
    Record<string, string | number | null>[]).map((t) => ({
    seq: t.seq as number, speaker: t.speaker as string, kind: t.kind as string, topic: t.topic as string,
    text: t.text as string, reply_to: t.reply_to as number | null, model: t.model as string | null,
    surface: t.surface as string, created_at: t.created_at as string,
    questions: parseJson<{ topic: string; text: string }[]>(t.questions as string, []),
    proposals: parseJson<string[]>(t.proposals as string, []),
  }));
  const answered = new Set(turns.map((t) => t.reply_to).filter((x) => x !== null));
  const lastCreator = [...turns].reverse().find((t) => t.speaker === "creator");
  const concepts = (db.prepare("SELECT * FROM concept WHERE project_id = ? ORDER BY rowid").all(pid) as
    Record<string, string | number | null>[]).map((c) => ({
    id: c.id as string, title: c.title as string, premise: c.premise as string, status: c.status as string,
    origin: c.origin as string, set_id: c.set_id as string | null, reject_reason: c.reject_reason as string,
    chosen: !!c.chosen, hero_image_idea: c.hero_image_idea as string,
    body: parseJson<Record<string, unknown>>(c.body as string, {}),
    parents: parseJson<{ id: string; took: string }[]>(c.parents as string, []),
    sample_shots: parseJson<string[]>(c.sample_shots as string, []),
  }));
  const conceptSets = (db.prepare("SELECT * FROM concept_set WHERE project_id = ? ORDER BY created_at, rowid").all(pid) as
    Record<string, string | number | null>[]).map((s) => ({
    id: s.id as string, distinct_ok: !!s.distinct_ok, forced: !!s.forced, created_at: s.created_at as string,
    notes: parseJson<string[]>(s.notes as string, []), recommendation_state: s.recommendation_state as string,
    reject_reason: s.reject_reason as string,
    recommendation: parseJson<{ concept_id?: string; summary?: string; criteria?: Record<string, string> }>(
      s.recommendation as string, {}),
  }));
  const brief = briefOf(briefs);
  const critiques = db.prepare("SELECT * FROM critique WHERE project_id = ? ORDER BY created_at DESC").all(pid) as
    { id: string; stage: string; role: string; verdict: string; summary: string; findings: string; checked: string;
      not_checked: string; created_at: string; resolved_at: string | null }[];
  const cast = db.prepare(
    "SELECT sc.shot_id, sc.character_id FROM shot_character sc JOIN shot s ON s.id = sc.shot_id WHERE s.project_id = ?",
  ).all(pid) as { shot_id: string; character_id: string }[];
  const approvals = db.prepare("SELECT stage, approved_at, via FROM stage_approval WHERE project_id = ?").all(pid) as
    { stage: string; approved_at: string | null; via: string }[];
  const jobs = db.prepare(
    `SELECT j.*, s.ord FROM render_job j LEFT JOIN shot s ON s.id = j.shot_id WHERE j.project_id = ?
     ORDER BY j.created_at DESC LIMIT 200`,
  ).all(pid) as Record<string, unknown>[];
  const seq = (db.prepare("SELECT COALESCE(MAX(seq), 0) AS s FROM change_event").get() as { s: number }).s;
  const adapters = db.prepare(
    "SELECT name, kind, cost_per_image_usd FROM plate_adapter WHERE enabled = 1 ORDER BY name",
  ).all() as { name: string; kind: string; cost_per_image_usd: number }[];
  return {
    seq,
    adapters,
    project: { ...project, theme: parseJson(project.theme as string, {}) },
    analysis: analysis ? {
      tempo_bpm: analysis.tempo_bpm,
      beats: parseJson<number[]>(analysis.beats as string, []),
      lines: parseJson<{ start: number; end: number; text: string }[]>(analysis.lines as string, []),
      peaks: parseJson<number[]>(analysis.waveform_peaks as string, []),
      loudness: thin(parseJson<number[]>(analysis.loudness as string, []), 240),
      verified_vocal_alignment: !!analysis.verified_vocal_alignment,
    } : null,
    shots: shots.map((s) => ({
      ...s,
      has_figure: !!s.has_figure, lip_sync: !!s.lip_sync, dirty: !!s.dirty,
      plate_authored: !!s.plate_authored, motion_authored: !!s.motion_authored,
      cast: cast.filter((c) => c.shot_id === s.id).map((c) => c.character_id),
      creative: parseJson<Record<string, unknown>>(s.creative, {}),
    })),
    assets: assets.map((a) => ({
      ...a, active: !!a.active, notes: notes.filter((n) => n.asset_version_id === a.id),
      proxy: a.kind === "clip" ? sibling(a.path, ".proxy.mp4") : null,
      poster: a.kind === "clip" ? sibling(a.path, ".poster.jpg") : null,
    })),
    characters: characters.map((c) => ({
      ...c,
      references: references.filter((r) => r.character_id === c.id).map((r) => ({
        id: r.id, path: r.path, purpose: r.purpose, description: r.description, is_primary: !!r.is_primary, ord: r.ord,
      })),
    })),
    approvals,
    jobs,
    artDirection: artDirectionOf(versions, briefs),
    brief,
    // The one consent state of the project: the Studio, the command line and the chat skills all read this row.
    assist: { state: assist?.assist ?? "not_asked", paused: !!assist?.paused, allowed_at: assist?.allowed_at ?? null,
      pending_turn: lastCreator && !answered.has(lastCreator.seq) ? lastCreator.seq : null },
    turns,
    concepts,
    conceptSets,
    // Measured facts as the engine last wrote them into the brief. Never an interpretation.
    sources: ((brief.pending ?? brief.approved)?.body?.identity as { measured?: unknown } | undefined)?.measured ?? null,
    overview: overviewOf(pid),
    critiques: critiques.map((c) => ({
      ...c, findings: parseJson(c.findings, []), checked: parseJson(c.checked, []), not_checked: parseJson(c.not_checked, []),
    })),
  };
}

// Versions as the Art view reads them. `required`: the latest version is a full Bible, so plates wait for approval
// (the engine enforces it; this only explains the disabled button).
type ArtRow = { id: string; version: number; profile: string; status: string; body: string; note: string;
  impact: string; created_at: string; approved_at: string | null; approved_via: string | null; brief_id: string | null };
type BriefRow = { id: string; version: number; status: string; body: string; note: string; changes: string;
  created_at: string; updated_at: string; approved_at: string | null; approved_via: string | null };

// Brief versions as the workspace reads them. `gate`: a project with a brief and no approved version cannot draft
// its storyboard (the engine enforces it; this only explains it).
function briefOf(rows: BriefRow[]) {
  const full = rows.map((r) => ({ ...r, body: parseJson<Record<string, any>>(r.body, {}), // eslint-disable-line @typescript-eslint/no-explicit-any
    changes: parseJson<Record<string, unknown>>(r.changes, {}) }));
  const approved = full.find((r) => r.status === "approved") || null;
  const pending = full.find((r) => r.status === "draft" || r.status === "in_review") || null;
  return {
    approved, pending, led: rows.length > 0,
    gate: rows.length > 0 && !approved ? "waits for the creative brief" : null,
    versions: full.map(({ id, version, status, note, created_at, approved_at, approved_via }) =>
      ({ id, version, status, note, created_at, approved_at, approved_via })),
  };
}

function artDirectionOf(rows: ArtRow[], briefs: BriefRow[]) {
  const approvedBrief = briefs.find((b) => b.status === "approved");
  const full = rows.map((r) => {
    const builtOn = briefs.find((b) => b.id === r.brief_id);
    return { ...r, body: parseJson<Record<string, unknown>>(r.body, {}), impact: parseJson(r.impact, {}),
      brief_version: builtOn?.version ?? null,
      brief_newer: !!approvedBrief && (!builtOn || approvedBrief.version > builtOn.version) };
  });
  const approved = full.find((r) => r.status === "approved") || null;
  const pending = full.find((r) => r.status === "draft" || r.status === "in_review") || null;
  const latest = full[full.length - 1];
  return {
    approved, pending,
    versions: full.map(({ id, version, profile, status, note, created_at, approved_at, approved_via }) =>
      ({ id, version, profile, status, note, created_at, approved_at, approved_via })),
    required: !!latest && latest.profile === "full" && !approved,
  };
}

export function queue() {
  const db = raw();
  const jobs = db.prepare(
    `SELECT j.id, j.project_id, j.state, j.progress, j.sec_per_frame, j.stop_reason, j.suggestion, j.priority,
       j.settings, j.created_at, j.started_at, j.ended_at, s.ord, p.title
     FROM render_job j LEFT JOIN shot s ON s.id = j.shot_id LEFT JOIN project p ON p.id = j.project_id
     WHERE j.state IN ('queued','running','paused') OR j.ended_at > strftime('%Y-%m-%dT%H:%M:%fZ','now','-1 hour')
     ORDER BY CASE j.state WHEN 'running' THEN 0 WHEN 'paused' THEN 1 WHEN 'queued' THEN 2 ELSE 3 END,
       j.priority, j.created_at`,
  ).all() as Record<string, unknown>[];
  const active = db.prepare("SELECT value FROM workspace_setting WHERE key = 'active_guard_profile'").get() as
    { value: string } | undefined;
  const name = parseJson<string>(active?.value, "balanced");
  const guard = db.prepare("SELECT * FROM guard_profile WHERE name = ?").get(name);
  const running = jobs.find((j) => j.state === "running");
  const samples = running
    ? db.prepare("SELECT at, free_pct, swap_mb, rss_mb FROM memory_sample WHERE job_id = ? ORDER BY at DESC LIMIT 90")
      .all(running.id as string).reverse()
    : [];
  const pausedRow = db.prepare("SELECT value FROM workspace_setting WHERE key = 'queue_paused'").get() as
    { value: string } | undefined;
  const paused = parseJson<boolean>(pausedRow?.value, false);
  return { jobs: jobs.map((j) => ({ ...j, settings: parseJson(j.settings as string, {}) })), guard, samples, paused };
}

// ---- Production read model (Feature 005). Reads only; every value comes from rows the engine wrote. ----

/** The shot numbers a critique's findings name, in order, once each. */
function findingShots(findings: string | null | undefined): number[] {
  const list = parseJson<{ shots?: unknown }[]>(findings, []);
  const out = new Set<number>();
  for (const f of Array.isArray(list) ? list : []) {
    for (const n of Array.isArray(f?.shots) ? f.shots : []) if (Number.isInteger(n) && (n as number) > 0) out.add(n as number);
  }
  return [...out].sort((a, b) => a - b);
}

type Db = ReturnType<typeof raw>;
const hasBriefs = (db: Db) => !!db.prepare("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'creative_brief'").get();

/**
 * The facts for every project, or for one, from a fixed number of grouped queries (research R9). The home and the
 * Overview both go through here, so they see the same facts.
 */
function gather(db: Db, only: string | null): ProductionFacts[] {
  const on = (col: string) => (only ? ` AND ${col} = ?` : "");
  const arg = only ? [only] : [];
  const projects = db.prepare(
    `SELECT id, title, aspect, mode, visual_look, idea, segment_start, segment_end, created_at, updated_at
     FROM project WHERE 1 = 1${on("id")} ORDER BY updated_at DESC`).all(...arg) as ProductionFacts["project"][];
  const shots = db.prepare(`SELECT project_id, id, ord, state, dirty FROM shot WHERE 1 = 1${on("project_id")} ORDER BY ord`).all(...arg) as
    { project_id: string; id: string; ord: number; state: ShotState; dirty: number }[];
  const assets = db.prepare(
    `SELECT s.project_id, s.ord, a.id, a.kind, a.path FROM asset_version a JOIN shot s ON s.id = a.shot_id
     WHERE a.active = 1 AND a.kind IN ('plate', 'clip')${on("s.project_id")} ORDER BY s.ord`).all(...arg) as
    { project_id: string; ord: number; id: string; kind: string; path: string | null }[];
  const approvals = db.prepare(`SELECT project_id, stage, approved_at FROM stage_approval WHERE 1 = 1${on("project_id")}`).all(...arg) as
    { project_id: string; stage: GateStage; approved_at: string | null }[];
  const art = db.prepare(
    `SELECT project_id, version, profile, status, impact, approved_at FROM art_direction
     WHERE status != 'superseded'${on("project_id")} ORDER BY version`).all(...arg) as
    { project_id: string; version: number; profile: string; status: string; impact: string; approved_at: string | null }[];
  const jobs = db.prepare(
    `SELECT project_id, kind, state, stop_reason, suggestion, ended_at, ord FROM (
       SELECT j.project_id, j.kind, j.state, j.stop_reason, j.suggestion, j.ended_at, s.ord,
         ROW_NUMBER() OVER (PARTITION BY j.project_id, j.shot_id, j.kind ORDER BY j.created_at DESC, j.rowid DESC) AS rn
       FROM render_job j LEFT JOIN shot s ON s.id = j.shot_id WHERE 1 = 1${on("j.project_id")}) WHERE rn = 1`).all(...arg) as
    ({ project_id: string } & ProductionFacts["jobs"][number])[];
  const requests = db.prepare(
    `SELECT project_id, ord, state FROM (
       SELECT s.project_id, s.ord, r.state,
         ROW_NUMBER() OVER (PARTITION BY r.shot_id ORDER BY r.created_at DESC, r.rowid DESC) AS rn
       FROM plate_request r JOIN shot s ON s.id = r.shot_id WHERE 1 = 1${on("s.project_id")}) WHERE rn = 1 AND state = 'failed'`).all(...arg) as
    { project_id: string; ord: number; state: string }[];
  const critiques = db.prepare(
    `SELECT project_id, id, stage, role, verdict, summary, created_at, findings FROM critique
     WHERE resolved_at IS NULL AND verdict IN ('revise', 'blocked')${on("project_id")} ORDER BY created_at`).all(...arg) as
    ({ project_id: string; findings: string } & ProductionFacts["critiques"][number])[];
  const delivery = db.prepare(`SELECT project_id, cover_path, target_folder FROM delivery WHERE 1 = 1${on("project_id")}`).all(...arg) as
    { project_id: string; cover_path: string | null; target_folder: string | null }[];
  const briefs = briefRows(db, only);

  const by = <T extends { project_id: string }>(rows: T[]) => {
    const m = new Map<string, T[]>();
    for (const r of rows) { const l = m.get(r.project_id); if (l) l.push(r); else m.set(r.project_id, [r]); }
    return (id: string) => m.get(id) ?? [];
  };
  const [shotsOf, assetsOf, approvalsOf, artOf, jobsOf, requestsOf, critiquesOf, deliveryOf] =
    [by(shots), by(assets), by(approvals), by(art), by(jobs), by(requests), by(critiques), by(delivery)] as const;

  return projects.map((project) => {
    const id = project.id;
    const versions = artOf(id);
    const approved = versions.find((v) => v.status === "approved") ?? null;
    const pending = versions.find((v) => v.status === "draft" || v.status === "in_review") ?? null;
    const latest = versions[versions.length - 1];
    // Shots whose asset in use was made under an earlier direction: the same rule as directionChanged() in lib/art.ts.
    const impact = parseJson<{ shots?: { shot: number; assets?: { id: string }[] }[] }>(approved?.impact, {});
    const inUse = new Set(assetsOf(id).map((a) => a.id));
    const stale = new Set((impact.shots ?? []).filter((s) => (s.assets ?? []).some((a) => inUse.has(a.id))).map((s) => s.shot));
    const d = deliveryOf(id)[0] ?? null;
    const cover = d?.cover_path && fs.existsSync(d.cover_path) ? d.cover_path : null;
    const plate = assetsOf(id).find((a) => a.kind === "plate" && a.path)?.path ?? null;
    const shown = pending?.status === "in_review" ? pending : approved ?? pending;
    return {
      project,
      artwork: cover ?? plate,
      shots: shotsOf(id).map((s) => ({ ord: s.ord, state: s.state, dirty: !!s.dirty, stale: stale.has(s.ord) })),
      approvals: approvalsOf(id).map(({ stage, approved_at }) => ({ stage, approved_at })),
      art: { status: (shown?.status ?? "none") as ProductionFacts["art"]["status"], version: shown?.version ?? null,
        approved_at: approved?.approved_at ?? null, required: !!latest && latest.profile === "full" && !approved },
      jobs: jobsOf(id).map(({ ord, kind, state, stop_reason, suggestion, ended_at }) => ({ ord, kind, state, stop_reason, suggestion, ended_at })),
      plateRequests: requestsOf(id).map(({ ord, state }) => ({ ord, state })),
      critiques: critiquesOf(id).map(({ id: cid, stage, role, verdict, summary, created_at, findings }) =>
        ({ id: cid, stage, role, verdict, summary, created_at, shots: findingShots(findings) })),
      delivered: d ? { target_folder: d.target_folder } : null,
      brief: briefs(id),
    };
  });
}

/**
 * The one place that knows Feature 004's creative_brief table (research R10). Without the table every project's
 * brief is "not available". With it: status, version and the entries the creator confirmed, nothing else. The
 * body is read defensively; an unexpected shape yields status and version only. Nothing is ever written.
 */
function briefRows(db: Db, only: string | null): (id: string) => BriefFacts {
  if (!hasBriefs(db)) return () => ({ available: false });
  let rows: { project_id: string; version: number; status: string; body: string | null }[] = [];
  try {
    rows = db.prepare(`SELECT project_id, version, status, body FROM creative_brief
      WHERE status != 'superseded'${only ? " AND project_id = ?" : ""} ORDER BY version`).all(...(only ? [only] : [])) as typeof rows;
  } catch {
    return () => ({ available: true, status: "none", version: null, revision: null, intention: [], experience: [], emotion: [] });
  }
  type Entry = { text?: unknown; label?: unknown; provenance?: unknown; aspect?: unknown };
  const mine = (list: unknown, keep: (e: Entry) => boolean = () => true): string[] =>
    (Array.isArray(list) ? list as Entry[] : []).filter((e) => e && e.provenance === "confirmed" && keep(e))
      .map((e) => String(e.text ?? e.label ?? "").trim()).filter(Boolean);
  return (id) => {
    const own = rows.filter((r) => r.project_id === id);
    const approved = own.find((r) => r.status === "approved") ?? null;
    const open = own.find((r) => r.status === "draft" || r.status === "in_review") ?? null;
    const shown = approved ?? open;
    if (!shown) return { available: true, status: "none", version: null, revision: null, intention: [], experience: [], emotion: [] };
    const body = parseJson<Record<string, unknown>>(shown.body, {});
    const emo = (body.emotion && typeof body.emotion === "object" ? body.emotion : {}) as Record<string, unknown>;
    const stagesOf = (Array.isArray(emo.stages) ? emo.stages as (Entry & { order?: number })[] : [])
      .slice().sort((a, b) => (a.order ?? 0) - (b.order ?? 0));
    const status = (open?.status === "in_review" ? "in_review" : approved ? "approved" : open!.status) as "draft" | "in_review" | "approved";
    return {
      available: true, status, version: status === "in_review" ? open!.version : shown.version,
      revision: approved && open ? open.version : null,
      intention: mine(body.intention), experience: mine(body.audience, (e) => e.aspect === "experience"),
      emotion: [...mine([emo.start]), ...mine(stagesOf), ...mine([emo.aftertaste])],
    };
  };
}

/** What the Overview tab adds to the board: the same production the home shows, and the film's recent activity. */
function overviewOf(pid: string) {
  const db = raw();
  const facts = gather(db, pid)[0];
  const notes = db.prepare(
    `SELECT n.at, n.decision, a.kind, s.ord FROM review_note n JOIN asset_version a ON a.id = n.asset_version_id
     JOIN shot s ON s.id = a.shot_id WHERE s.project_id = ? ORDER BY n.at DESC LIMIT 20`).all(pid) as ActivityFacts["notes"];
  const jobs = db.prepare(
    `SELECT j.ended_at, j.state, j.kind, s.ord FROM render_job j LEFT JOIN shot s ON s.id = j.shot_id
     WHERE j.project_id = ? AND j.ended_at IS NOT NULL ORDER BY j.ended_at DESC LIMIT 20`).all(pid) as ActivityFacts["jobs"];
  const art = db.prepare("SELECT version, created_at, approved_at FROM art_direction WHERE project_id = ? ORDER BY version DESC LIMIT 10")
    .all(pid) as ActivityFacts["art"];
  const critiques = (db.prepare(
    "SELECT id, stage, created_at, role, verdict, findings FROM critique WHERE project_id = ? ORDER BY created_at DESC LIMIT 10")
    .all(pid) as (ActivityFacts["critiques"][number] & { findings: string })[])
    .map(({ findings, ...c }) => ({ ...c, shots: findingShots(findings) }));
  const concept = db.prepare(
    "SELECT title, premise FROM concept WHERE project_id = ? AND chosen = 1").get(pid) as
    { title: string; premise: string } | undefined;
  return {
    production: production(facts),
    activity: activity({ project: { id: pid, created_at: facts.project.created_at }, approvals: facts.approvals, art, notes, jobs, critiques }),
    brief: facts.brief,
    idea: facts.project.idea || "",
    concept: concept ?? null,
  };
}
