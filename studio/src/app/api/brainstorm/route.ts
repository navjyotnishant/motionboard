// Quick Start: three concepts with shot lists, as before, now under the same policy as Creative Discovery
// (research R23). The engine writes the prompt and checks the project's consent (`mb concepts prompt`); the one
// restricted helper carries it to the creator's local Claude; the concepts are saved with `mb concepts add` as
// they always were. This route starts no command of its own.
import fs from "node:fs";
import path from "node:path";
import { connection, NextResponse } from "next/server";
import { z } from "zod";
import { engineRefusal, failure } from "@/lib/assisted";
import { askClaude, extractJson, HTTP_STATUS } from "@/lib/claude";
import { raw } from "@/lib/db";
import { build, runMb } from "@/lib/mb";

const Body = z.object({
  project_id: z.string().regex(/^[0-9A-Za-z]{4,40}$/),
  answers: z.object({ mood: z.string().max(400).optional(), world: z.string().max(400).optional(),
    characters: z.string().max(400).optional(), look: z.string().max(60).optional() }),
});

const Concept = z.object({
  title: z.string(), premise: z.string().default(""), hero_image_idea: z.string().default(""),
  mode: z.string(), look: z.string(), sample_shots: z.array(z.string()).default([]),
  shots: z.array(z.object({ visual: z.string().optional(), action: z.string(), camera: z.string().optional(),
    has_figure: z.boolean().optional(), lip_sync: z.boolean().optional() })).default([]),
});

export async function POST(req: Request) {
  await connection();
  const parsed = Body.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return failure(400, "BAD_REQUEST", parsed.error.issues[0]?.message || "bad request");
  const p = raw().prepare("SELECT id, folder FROM project WHERE id = ?").get(parsed.data.project_id) as
    { id: string; folder: string } | undefined;
  if (!p) return failure(404, "NOT_FOUND", "no such project");
  const a = parsed.data.answers;
  const asked = await runMb(["concepts", "prompt", "-p", p.id,
    ...(a.mood ? ["--mood", a.mood] : []), ...(a.world ? ["--world", a.world] : []),
    ...(a.characters ? ["--characters", a.characters] : []), ...(a.look ? ["--look", a.look] : [])]);
  if (!asked.ok) return engineRefusal(asked);
  const modes = asked.data.modes as string[];
  const looks = asked.data.looks as string[];

  let concepts: z.infer<typeof Concept>[] | null = null;
  let why = "";
  for (let attempt = 0; attempt < 2 && !concepts; attempt++) {
    const out = await askClaude(String(asked.data.prompt));
    if (!out.ok) return failure(HTTP_STATUS[out.code], out.code, out.message);
    try {
      const j = extractJson(out.text) as { concepts: unknown[] };
      concepts = z.array(Concept).min(1).parse(j.concepts).slice(0, 3)
        .map((c) => ({ ...c, mode: modes.includes(c.mode) ? c.mode : modes[0], look: looks.includes(c.look) ? c.look : looks[0] }));
    } catch (e) {
      why = String(e).slice(0, 200);
    }
  }
  if (!concepts) return failure(502, "BAD_ANSWER", `Claude's answer was not usable: ${why}`);

  const dir = path.join(p.folder, "concepts");
  fs.mkdirSync(dir, { recursive: true });
  const file = path.join(dir, `brainstorm-${Date.now()}.json`);
  fs.writeFileSync(file, JSON.stringify({ concepts }, null, 2));
  const saved = await runMb(build("concepts_add", { project: p.id, file }));
  const ids = ((saved.data.concepts as { id: string }[]) || []).map((c) => c.id);
  concepts.forEach((c, i) => {
    fs.writeFileSync(path.join(dir, `shots-${ids[i] || i}.json`), JSON.stringify({ shots: c.shots }, null, 2));
  });
  return NextResponse.json({ concepts: concepts.map((c, i) => ({ ...c, id: ids[i] || null,
    shots_file: path.join(dir, `shots-${ids[i] || i}.json`) })) });
}
