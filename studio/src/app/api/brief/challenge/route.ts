// A constructive challenge of the brief, of one entry, or of one direction. It is stored as a review and changes
// no entry and no concept.
import { connection } from "next/server";
import { z } from "zod";
import { assisted, failure } from "@/lib/assisted";

const Body = z.object({
  project_id: z.string().regex(/^[0-9A-Za-z]{4,40}$/),
  about: z.string().regex(/^[0-9A-Za-z]{3,40}$/).optional(),
});

export async function POST(req: Request) {
  await connection();
  const parsed = Body.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return failure(400, "BAD_REQUEST", parsed.error.issues[0]?.message || "bad request");
  const { project_id: p, about } = parsed.data;
  const on = about ? ["--about", about] : [];
  return assisted(["brief", "prompt", "-p", p, "--kind", "challenge", ...on],
    () => ["brief", "ingest", "-p", p, "--kind", "challenge", ...on]);
}
