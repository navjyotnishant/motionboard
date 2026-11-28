// Quick Start: three concepts with shot lists, as before, now under the same policy as Creative Discovery
// (research R23). The engine writes the prompt and checks the project's consent (`mb concepts prompt`); the one
// restricted helper carries it to the creator's local Claude; the concepts are saved with `mb concepts add` as
// they always were. This route starts no command of its own. It fails safely: exactly three concepts, each with
// exactly the asked number of shot ideas, or none; and no cards unless the engine saved all three and their shot
// lists were written. A short answer is never filled out with the mode's own shots.
import fs from "node:fs";
import path from "node:path";
import { connection, NextResponse } from "next/server";
import { z } from "zod";
import { engineRefusal, failure } from "@/lib/assisted";
import { askClaude, extractJson, HTTP_STATUS } from "@/lib/claude";
import { raw } from "@/lib/db";
import { build, runMb } from "@/lib/mb";
import { QUICK_START_COUNT, readConcepts, savedIds, type QuickConcept } from "@/lib/quickstart";

const Body = z.object({
  project_id: z.string().regex(/^[0-9A-Za-z]{4,40}$/),
  answers: z.object({ mood: z.string().max(400).optional(), world: z.string().max(400).optional(),
    characters: z.string().max(400).optional(), look: z.string().max(60).optional() }),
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
  const shots = Number(asked.data.shots); // the engine's prompt asks for exactly this many shot ideas per concept
  if (!Number.isInteger(shots) || shots < 1) return failure(500, "INTERNAL", "the Quick Start prompt gave no shot count");

  let concepts: QuickConcept[] | null = null;
  let why = "";
  for (let attempt = 0; attempt < 2 && !concepts; attempt++) {
    const out = await askClaude(String(asked.data.prompt));
    if (!out.ok) return failure(HTTP_STATUS[out.code], out.code, out.message);
    let answer: unknown;
    try { answer = extractJson(out.text); } catch (e) { why = String(e).slice(0, 200); continue; }
    const read = readConcepts(answer, modes, looks, shots);
    if (read.ok) concepts = read.concepts;
    else why = read.why;
  }
  if (!concepts) return failure(502, "BAD_ANSWER", `Claude's answer was not usable: ${why}`);

  // Saved means saved: every concept in the database and every shot list on disk, or an error and no cards.
  const dir = path.join(p.folder, "concepts");
  const file = path.join(dir, `brainstorm-${Date.now()}.json`);
  const written: string[] = [];
  const undo = () => { for (const f of [file, ...written]) try { fs.rmSync(f, { force: true }); } catch { /* best effort */ } };
  try {
    fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(file, JSON.stringify({ concepts }, null, 2));
  } catch (e) {
    undo();
    return failure(500, "SAVE_FAILED", `The concepts could not be saved: ${String(e).slice(0, 200)}`);
  }
  const saved = await runMb(build("concepts_add", { project: p.id, file }));
  const ids = savedIds(saved, QUICK_START_COUNT);
  if (!ids) {
    undo();
    const said = saved.ok ? `the engine saved ${(saved.data.concepts as unknown[] | undefined)?.length ?? 0} of ${QUICK_START_COUNT}`
      : saved.error?.message || "the engine refused";
    return failure(500, "SAVE_FAILED", `The concepts could not be saved: ${said}`, { cause: saved.error?.code ?? null });
  }
  const files = ids.map((cid) => path.join(dir, `shots-${cid}.json`));
  try {
    concepts.forEach((c, i) => { fs.writeFileSync(files[i], JSON.stringify({ shots: c.shots }, null, 2)); written.push(files[i]); });
  } catch (e) {
    undo();
    return failure(500, "SAVE_FAILED", `The concepts' shot lists could not be written: ${String(e).slice(0, 200)}`);
  }
  return NextResponse.json({ concepts: concepts.map((c, i) => ({ ...c, id: ids[i], shots_file: files[i] })) });
}
