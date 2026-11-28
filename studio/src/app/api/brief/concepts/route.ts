// Explore concept directions, combine two or more, or ask for alternatives to one. Stored directions are always
// "explored": nothing here selects a direction, and no route does. Selecting is `concept_select` on the bridge,
// the creator's own click.
import { connection } from "next/server";
import { z } from "zod";
import { assisted, failure } from "@/lib/assisted";

const id = z.string().regex(/^[0-9A-Za-z]{4,40}$/);
const Body = z.object({ project_id: id, force: z.boolean().optional(), combine: z.array(id).min(1).max(6).optional() });

export async function POST(req: Request) {
  await connection();
  const parsed = Body.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return failure(400, "BAD_REQUEST", parsed.error.issues[0]?.message || "bad request");
  const { project_id: p, force, combine } = parsed.data;
  if (combine) {
    const from = ["--concepts", combine.join(",")];
    return assisted(["brief", "prompt", "-p", p, "--kind", "combine", ...from],
      () => ["brief", "ingest", "-p", p, "--kind", "combine", ...from]);
  }
  return assisted(["brief", "prompt", "-p", p, "--kind", "concepts", ...(force ? ["--force"] : [])],
    () => ["brief", "ingest", "-p", p, "--kind", "concepts"]);
}
