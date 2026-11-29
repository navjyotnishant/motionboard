// Quick Start (post-merge review, issue 3): what makes a model's answer usable, and what makes it saved. Pure, so
// the route and its tests share one rule. Quick Start promises exactly three concepts, each with exactly the number
// of shot ideas the engine's prompt asked for. Anything else is refused, never trimmed or padded, and nothing is
// reported as saved unless the engine saved all three.
import { z } from "zod";

export const QUICK_START_COUNT = 3;

const Shot = z.object({ visual: z.string().optional(), action: z.string(), camera: z.string().optional(),
  has_figure: z.boolean().optional(), lip_sync: z.boolean().optional() });

export const Concept = z.object({
  title: z.string().trim().min(1), premise: z.string().default(""), hero_image_idea: z.string().default(""),
  mode: z.string(), look: z.string(), sample_shots: z.array(z.string()).default([]),
  shots: z.array(Shot), // required: a missing list is an incomplete concept, never an empty one
});
export type QuickConcept = z.infer<typeof Concept>;

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

/**
 * The model's parsed answer as exactly three concepts, each with exactly `shots` shot ideas, mode and look kept to
 * the ones the engine offers. Anything else is refused with the reason.
 */
export function readConcepts(answer: unknown, modes: string[], looks: string[], shots: number):
  { ok: true; concepts: QuickConcept[] } | { ok: false; why: string } {
  const list = (answer as { concepts?: unknown } | null)?.concepts;
  if (!Array.isArray(list)) return { ok: false, why: "the answer has no list of concepts" };
  if (list.length !== QUICK_START_COUNT) {
    return { ok: false, why: `the answer has ${plural(list.length, "concept", "concepts")}, not ${QUICK_START_COUNT}` };
  }
  for (const [i, c] of list.entries()) {
    const ideas = (c as { shots?: unknown } | null)?.shots;
    if (!Array.isArray(ideas)) return { ok: false, why: `concept ${i + 1} has no shot ideas, not ${shots}` };
    if (ideas.length !== shots) {
      return { ok: false, why: `concept ${i + 1} has ${plural(ideas.length, "shot idea", "shot ideas")}, not ${shots}` };
    }
  }
  const parsed = z.array(Concept).safeParse(list);
  if (!parsed.success) {
    const issue = parsed.error.issues[0];
    return { ok: false, why: `concept ${Number(issue?.path[0] ?? 0) + 1}: ${issue?.path.slice(1).join(".") || "shape"} ${issue?.message ?? ""}`.trim() };
  }
  return { ok: true, concepts: parsed.data.map((c) => ({ ...c, mode: modes.includes(c.mode) ? c.mode : modes[0],
    look: looks.includes(c.look) ? c.look : looks[0] })) };
}

/** The ids `mb concepts add` returned, only when it saved every concept it was given; otherwise null. */
export function savedIds(report: { ok: boolean; data?: Record<string, unknown> }, expected: number): string[] | null {
  if (!report.ok) return null;
  const list = report.data?.concepts;
  if (!Array.isArray(list) || list.length !== expected) return null;
  const ids = list.map((c) => (c as { id?: unknown })?.id);
  return ids.every((i) => typeof i === "string" && i.length > 0) ? (ids as string[]) : null;
}
