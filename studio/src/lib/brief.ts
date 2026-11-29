// View-model helpers for the Creative Brief workspace. Pure functions: no fetch, no DOM. The engine owns every
// rule; these only arrange what it stored so a reading is never shown as a decision.

export type Provenance = "confirmed" | "inferred" | "recommended" | "rejected";
export type Entry = {
  id: string; text?: string; label?: string; provenance: Provenance; reasoning?: string; confidence?: string;
  turn?: number; kind?: string; aspect?: string; about?: string; reject_reason?: string; resolved?: boolean;
  resolved_by?: string; via?: string; updated_at?: string;
  order?: number; from?: number; to?: number; change?: string; peak?: boolean;
};
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Body = Record<string, any>;

export const SECTIONS = ["identity", "intention", "audience", "emotion", "direction", "metaphor", "characters",
  "boundaries", "preferences", "production", "open_questions", "rationale"] as const;
export type Section = (typeof SECTIONS)[number];
export const TITLES: Record<Section, string> = {
  identity: "Project identity and source material", intention: "Creative intention",
  audience: "Target audience and intended experience", emotion: "Emotional architecture",
  direction: "Selected narrative and concept direction", metaphor: "Central metaphor and visual opportunities",
  characters: "Characters and relationships", boundaries: "Creative boundaries and non-negotiables",
  preferences: "Strong preferences and areas of creative freedom", production: "Production constraints and risks",
  open_questions: "Outstanding questions", rationale: "Rationale behind major choices",
};
/** Sections the creator can add an entry to by name. */
export const ENTRY_SECTIONS: Section[] = ["intention", "audience", "direction", "metaphor", "characters", "boundaries",
  "preferences", "production", "open_questions", "rationale"];
export const KINDS: Partial<Record<Section, string[]>> = {
  boundaries: ["non_negotiable", "avoid"], preferences: ["strong_preference", "creative_freedom"],
  production: ["constraint", "risk"],
};
export const ASPECTS: Partial<Record<Section, string[]>> = {
  audience: ["who", "experience", "platform", "discovery"], metaphor: ["central", "opportunity"],
};

/** Wording and colour for each provenance. The words carry the meaning; colour only repeats it. */
export const PROVENANCE: Record<Provenance, { label: string; tone: string; order: number }> = {
  confirmed: { label: "Confirmed by you", tone: "var(--ok)", order: 0 },
  inferred: { label: "Motionboard's reading", tone: "var(--info)", order: 1 },
  recommended: { label: "Suggested, not accepted", tone: "var(--warn)", order: 2 },
  rejected: { label: "Rejected", tone: "var(--idle)", order: 3 },
};
export const textOf = (e: Entry) => (e.text === undefined && e.label !== undefined ? e.label : e.text) || "";
export const isStage = (e: Entry) => e.label !== undefined && e.text === undefined;

/** Every entry of a section, in document order. */
export function entriesOf(body: Body, section: Section): Entry[] {
  const v = body?.[section];
  if (section === "identity") return [];
  if (section === "direction") return (v?.entries as Entry[]) || [];
  if (section === "emotion") {
    const stages = [...((v?.stages as Entry[]) || [])].sort((a, b) => (a.order ?? 0) - (b.order ?? 0));
    return [v?.start, ...stages, v?.resolution?.entry, v?.aftertaste].filter(Boolean) as Entry[];
  }
  return (v as Entry[]) || [];
}

export function allEntries(body: Body): { section: Section; entry: Entry }[] {
  return SECTIONS.flatMap((s) => entriesOf(body, s).map((entry) => ({ section: s, entry })));
}

/** Grouped for display: confirmed first, then readings, suggestions, and rejected last. */
export function grouped(entries: Entry[]): { provenance: Provenance; entries: Entry[] }[] {
  return (Object.keys(PROVENANCE) as Provenance[])
    .sort((a, b) => PROVENANCE[a].order - PROVENANCE[b].order)
    .map((p) => ({ provenance: p, entries: entries.filter((e) => e.provenance === p) }))
    .filter((g) => g.entries.length);
}

export const openQuestions = (body: Body) =>
  entriesOf(body, "open_questions").filter((e) => !e.resolved && e.provenance !== "rejected");
export const unconfirmed = (body: Body) =>
  allEntries(body).filter((x) => x.section !== "open_questions"
    && (x.entry.provenance === "inferred" || x.entry.provenance === "recommended"));

/** What the engine will refuse approval for. The same two rules, shown before the creator presses Approve. */
export function approvalBlocks(body: Body): string[] {
  const out: string[] = [];
  if (!entriesOf(body, "intention").some((e) => e.provenance === "confirmed")) {
    out.push("The creative intention has no entry confirmed by you.");
  }
  if (!entriesOf(body, "audience").some((e) => e.provenance === "confirmed" && e.aspect === "experience")) {
    out.push("The intended audience experience has no entry confirmed by you.");
  }
  return out;
}

export type Stage = { id: string; label: string; left: number; width: number; peak: boolean; provenance: Provenance;
  timed: boolean; timeLabel: string };
/**
 * Stages laid over the segment, as percentages. A stage with no time range shares the span evenly by order.
 * A time range is the creator's when they confirmed the stage; otherwise it is Motionboard's reading. It is never
 * a measured marker, and nothing here draws on the loudness curve.
 */
export function arcLayout(body: Body, duration: number | null): Stage[] {
  const stages = [...((body?.emotion?.stages as Entry[]) || [])].sort((a, b) => (a.order ?? 0) - (b.order ?? 0));
  const n = stages.length;
  return stages.map((s, i) => {
    const timed = typeof s.from === "number" && typeof s.to === "number" && !!duration && duration > 0;
    const left = timed ? Math.max(0, Math.min(100, (s.from! / duration!) * 100)) : (i / n) * 100;
    const right = timed ? Math.max(0, Math.min(100, (s.to! / duration!) * 100)) : ((i + 1) / n) * 100;
    return {
      id: s.id, label: s.label || "", left, width: Math.max(1, right - left), peak: !!s.peak, provenance: s.provenance,
      timed,
      timeLabel: !timed ? "no time range" : s.provenance === "confirmed" ? "time range set by you"
        : "time range: Motionboard's reading, not measured",
    };
  });
}

export type Changes = {
  added?: Record<string, { id: string; text: string }[]>; removed?: Record<string, { id: string; text: string }[]>;
  changed?: Record<string, { id: string; text: string; fields: Record<string, { from: unknown; to: unknown }> }[]>;
  fields?: { path: string; from: unknown; to: unknown }[];
  counts?: { added: number; removed: number; changed: number; fields: number };
};
/** One readable line per change between two versions. */
export function changeLines(changes: Changes | null | undefined): string[] {
  if (!changes) return [];
  const title = (s: string) => TITLES[s as Section] || s;
  const out: string[] = [];
  for (const [s, list] of Object.entries(changes.added || {})) for (const e of list) out.push(`Added to ${title(s)}: ${e.text}`);
  for (const [s, list] of Object.entries(changes.removed || {})) for (const e of list) out.push(`Removed from ${title(s)}: ${e.text}`);
  for (const [s, list] of Object.entries(changes.changed || {})) {
    for (const e of list) {
      const what = Object.entries(e.fields).map(([k, v]) =>
        k === "provenance" ? `${PROVENANCE[v.from as Provenance]?.label ?? v.from} → ${PROVENANCE[v.to as Provenance]?.label ?? v.to}`
          : k === "text" || k === "label" ? "reworded" : `${k} changed`);
      out.push(`Changed in ${title(s)}: ${e.text} (${what.join("; ")})`);
    }
  }
  for (const f of changes.fields || []) {
    out.push(f.path === "identity.measured" ? "The song was measured again" : `${f.path} changed`);
  }
  return out;
}

export type AssistState = { state: "not_asked" | "allowed" | "declined"; paused: boolean; allowed_at: string | null };
export const assistActive = (a: AssistState | null | undefined) => !!a && a.state === "allowed" && !a.paused;
export const statusLabel = (v: { status: string; version: number } | null | undefined) =>
  !v ? "No brief" : v.status === "draft" ? `Draft v${v.version}` : v.status === "in_review" ? `Awaiting your review v${v.version}`
    : v.status === "approved" ? `Approved v${v.version}` : `Superseded v${v.version}`;

const VERDICT_WORDS: Record<string, string> = { ready: "Ready", revise: "Needs revision", blocked: "Blocked" };
const CRITIQUE_STAGE_WORDS: Record<string, string> = { concept: "Concept", art_direction: "Art direction", plate: "Plates",
  rough_cut: "Rough cut", brief: "Brief" };
/** A challenge's heading in words, e.g. "Blocked · Concept", not the raw "blocked · concept". */
export function challengeLabel(verdict: string, stage: string): string {
  const word = (s: string) => (s ? s[0].toUpperCase() + s.slice(1).replace(/_/g, " ") : s);
  return `${VERDICT_WORDS[verdict] ?? word(verdict)} · ${CRITIQUE_STAGE_WORDS[stage] ?? word(stage)}`;
}
