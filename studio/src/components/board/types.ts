import type { Activity, BriefFacts, Production } from "@/lib/production";
export type Shot = {
  id: string; ord: number; start: number; end: number; frames: number; lyric: string; visual: string;
  action: string; camera: string; has_figure: boolean; lip_sync: boolean; plate_prompt: string;
  motion_prompt: string; state: string; dirty: boolean; updated_at: string; cast: string[]; creative: Creative;
  // 0004: a prompt the creator wrote is an override the engine never rewrites; *_base is the generated prompt
  plate_authored: boolean; motion_authored: boolean; plate_base: string | null; motion_base: string | null;
};
export type Motif = { name: string; state?: string };
export type Creative = {
  intent?: string; audience?: string; metaphor?: string; motifs?: Motif[]; continuity?: string;
  materials?: string[]; objects?: string[]; // names of Bible materials and objects this shot shows
};
export type Note = { id: string; asset_version_id: string; decision: string; text: string; at: string };
export type Asset = {
  id: string; shot_id: string; kind: "plate" | "clip" | "prompt"; path: string | null; text: string | null;
  source: string; cost_usd: number; active: boolean; created_at: string; notes: Note[];
  proxy?: string | null; poster?: string | null;
};
export type Reference = { id: string; path: string; purpose: string; description: string; is_primary: boolean; ord: number };
export type Character = {
  id: string; name: string; reference_image: string | null; style_line: string; references: Reference[];
};
export type Impact = {
  changed?: string[]; characters?: string[]; motifs?: string[]; materials?: string[]; objects?: string[];
  review_only?: string[];
  shots?: { shot: number; reasons: string[]; assets: { id: string; kind: string; created_at: string }[] }[];
};
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Bible = Record<string, any>;
export type ArtVersion = {
  id: string; version: number; profile: "compact" | "full"; status: "draft" | "in_review" | "approved" | "superseded";
  body: Bible; note: string; impact: Impact; created_at: string; approved_at: string | null; approved_via: string | null;
  // 0005: the approved brief version this Bible was built on, and whether a newer brief is approved now
  brief_version?: number | null; brief_newer?: boolean;
};
export type Finding = {
  observation: string; audience_impact: string; implication: string; recommendation: string; shots: number[]; motif?: string;
};
export type Critique = {
  id: string; stage: string; role: string; verdict: "ready" | "revise" | "blocked"; summary: string; findings: Finding[];
  checked: string[]; not_checked: string[]; created_at: string; resolved_at: string | null;
};
export type BriefVersion = {
  id: string; version: number; status: "draft" | "in_review" | "approved" | "superseded"; note: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  body: Record<string, any>; changes: Record<string, unknown>; created_at: string; updated_at: string;
  approved_at: string | null; approved_via: string | null;
};
export type Turn = {
  seq: number; speaker: "creator" | "motionboard"; kind: string; topic: string; text: string;
  questions: { topic: string; text: string }[]; proposals: string[]; reply_to: number | null; model: string | null;
  surface: string; created_at: string;
};
export type Concept = {
  id: string; title: string; premise: string; status: "explored" | "shortlisted" | "rejected" | "selected";
  origin: string; set_id: string | null; reject_reason: string; chosen: boolean; hero_image_idea: string;
  body: Record<string, string | string[]>; parents: { id: string; took: string }[]; sample_shots: string[];
};
export type ConceptSet = {
  id: string; distinct_ok: boolean; forced: boolean; notes: string[]; created_at: string;
  recommendation: { concept_id?: string; summary?: string; criteria?: Record<string, string> };
  recommendation_state: "proposed" | "accepted" | "rejected"; reject_reason: string;
};
export type Sources = {
  measured: { name: string; value: unknown; how: string }[]; derived: { name: string; value: unknown; from: string }[];
  not_measured: string[];
};
export type Job = {
  id: string; shot_id: string | null; ord: number | null; state: string; progress: number;
  sec_per_frame: number | null; stop_reason: string | null; suggestion: string | null; created_at: string;
  settings?: string | Record<string, unknown>;
};
export type Board = {
  seq: number;
  adapters: { name: string; kind: string; cost_per_image_usd: number }[];
  project: {
    id: string; title: string; folder: string; aspect: "9:16" | "16:9"; mode: string | null; visual_look: string | null;
    segment_start: number | null; segment_end: number | null; synthetic_people: number; theme: Record<string, unknown>;
  };
  analysis: { tempo_bpm: number | null; beats: number[]; lines: { start: number; end: number; text: string }[];
    peaks: number[]; loudness?: number[]; verified_vocal_alignment: boolean } | null;
  shots: Shot[];
  assets: Asset[];
  characters: Character[];
  approvals: { stage: string; approved_at: string | null; via: string }[];
  jobs: Job[];
  artDirection: {
    approved: ArtVersion | null; pending: ArtVersion | null; required: boolean;
    versions: Omit<ArtVersion, "body" | "impact">[];
  };
  brief: {
    approved: BriefVersion | null; pending: BriefVersion | null; led: boolean; gate: string | null;
    versions: Omit<BriefVersion, "body" | "changes" | "updated_at">[];
  };
  assist: { state: "not_asked" | "allowed" | "declined"; paused: boolean; allowed_at: string | null;
    pending_turn: number | null };
  turns: Turn[];
  concepts: Concept[];
  conceptSets: ConceptSet[];
  sources: Sources | null;
  critiques: Critique[];
  // Feature 005: the production read model for this film, as the dashboard shows it, and its recent activity
  overview: { production: Production; activity: Activity[]; brief: BriefFacts; idea: string;
    concept: { title: string; premise: string } | null };
};

export const activeAsset = (b: Board, shotId: string, kind: "plate" | "clip") =>
  b.assets.find((a) => a.shot_id === shotId && a.kind === kind && a.active) || null;
export const versions = (b: Board, shotId: string, kind: "plate" | "clip") =>
  b.assets.filter((a) => a.shot_id === shotId && a.kind === kind);
export const lastJob = (b: Board, shotId: string) => b.jobs.find((j) => j.shot_id === shotId) || null;
