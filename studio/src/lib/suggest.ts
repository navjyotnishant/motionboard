// Suggestions the creator asks for in the brief: one field, the idea, or the emotional architecture. The request
// shape, the engine argv it becomes, and the words for a failure. No prompt is written here: the engine builds it
// (`mb brief suggest`), checks consent and checks the reply. Nothing a suggestion returns is stored by the request.
import { z } from "zod";

export const FIELD_SECTIONS = ["intention", "audience", "metaphor", "characters", "boundaries", "preferences",
  "production", "rationale"] as const;
export type FieldSection = (typeof FIELD_SECTIONS)[number];

const id = z.string().regex(/^[0-9A-Za-z]{4,40}$/);
export const SuggestBody = z.discriminatedUnion("for", [
  z.object({ for: z.literal("field"), project_id: id, section: z.enum(FIELD_SECTIONS),
    kind: z.enum(["non_negotiable", "avoid", "strong_preference", "creative_freedom", "constraint", "risk"]).optional(),
    aspect: z.enum(["who", "experience", "platform", "discovery", "central", "opportunity"]).optional(),
    draft: z.string().max(4000).optional(), prompt_only: z.boolean().optional() }),
  z.object({ for: z.literal("idea"), project_id: id, draft: z.string().max(4000).optional(), prompt_only: z.boolean().optional() }),
  z.object({ for: z.literal("emotion"), project_id: id, prompt_only: z.boolean().optional() }),
]);
export type SuggestRequest = z.infer<typeof SuggestBody>;

/** The engine argv for the prompt; the same argv plus `--reply FILE` checks the answer. */
export function suggestArgs(b: SuggestRequest): string[] {
  const out = ["brief", "suggest", "-p", b.project_id, "--for", b.for];
  if (b.for === "field") {
    out.push("--section", b.section);
    if (b.kind) out.push("--kind", b.kind);
    if (b.aspect) out.push("--aspect", b.aspect);
  }
  if (b.for !== "emotion" && b.draft !== undefined) out.push("--draft", b.draft);
  return out;
}

export type FieldSuggestion = { for: "field"; section: FieldSection; field_kind: string | null; aspect: string | null;
  text: string; reasoning: string };
export type IdeaSuggestion = { for: "idea"; original: string; idea: string; kept: string; changed: string; reasoning: string };
export type ArcStage = { label: string; change?: string; peak?: boolean; from?: number; to?: number };
export type Arc = { start?: string; stages: ArcStage[]; resolution?: { type: string; text?: string }; aftertaste?: string };
export type EmotionSuggestion = { for: "emotion"; arc: Arc; reasoning: string; times: string | null; dropped_times: number[] };

/** What to tell the creator when a request fails. Their own text is never touched, so every message says so. */
export function failureMessage(status: number, body: { error?: string; message?: string } | null): string {
  const kept = " Your text is unchanged.";
  const code = body?.error;
  if (code === "CONSENT_REQUIRED") return "Claude is not allowed for this project right now (declined or paused). Nothing was sent." + kept;
  if (code === "BAD_ANSWER") return "Claude's answer could not be used. Try again." + kept;
  if (code?.startsWith("CLAUDE_")) return (body?.message || "Claude is not available.") + kept;
  if (code === "NOT_FOUND") return (body?.message || "Not found.") + kept;
  if (status === 0) return "The Studio could not be reached." + kept;
  return (body?.message || "The suggestion failed.") + kept;
}

/** The prompts the consent bar can show before anything is sent: the conversation's, and each suggestion's. */
export const PROMPT_CHOICES: { value: string; label: string; req?: { for: "field" | "idea" | "emotion"; section?: FieldSection; kind?: string } }[] = [
  { value: "discover", label: "Conversation (next reply)" },
  { value: "idea", label: "Idea suggestion", req: { for: "idea" } },
  { value: "emotion", label: "Emotional arc suggestion", req: { for: "emotion" } },
  ...FIELD_SECTIONS.map((section) => {
    const kind = ({ boundaries: "non_negotiable", preferences: "strong_preference", production: "constraint" } as Record<string, string>)[section];
    return { value: `field:${section}`, label: `Field suggestion: ${section.replace(/_/g, " ")}${kind ? ` (${kind.replace(/_/g, " ")})` : ""}`,
      req: { for: "field" as const, section, ...(kind ? { kind } : {}) } };
  }),
];
