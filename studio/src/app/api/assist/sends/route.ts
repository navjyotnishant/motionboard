// What the consent panel shows: the project's consent state (the same `project_assist` row the CLI and the chat
// skills use), the manifest of what a call of this kind contains, and whether a restricted call can be made at
// all. With `prompt=1` it also returns the exact text of the next call, which the engine gives only with consent.
// Reads only: it changes nothing and calls no model.
import { connection, NextResponse } from "next/server";
import { z } from "zod";
import { engineRefusal, failure } from "@/lib/assisted";
import { claudeReady } from "@/lib/claude";
import { runMb } from "@/lib/mb";

const Query = z.object({
  project_id: z.string().regex(/^[0-9A-Za-z]{4,40}$/),
  kind: z.enum(["discover", "concepts", "challenge", "quick_start"]).default("discover"),
  prompt: z.enum(["0", "1"]).default("0"),
});
const NEVER = ["Song audio, any audio file", "Reference images, plates, clips, any media file",
  "Keys or tokens, local file paths and the project folder (paths are removed from your text wherever they can be "
    + "recognised; a bare file name or a relative folder with no file name cannot always be told from ordinary words "
    + "and is sent as written)"];

export async function GET(req: Request) {
  await connection();
  const parsed = Query.safeParse(Object.fromEntries(new URL(req.url).searchParams));
  if (!parsed.success) return failure(400, "BAD_REQUEST", parsed.error.issues[0]?.message || "bad request");
  const { project_id: p, kind, prompt } = parsed.data;
  const status = await runMb(["assist", "-p", p, "--status"]);
  if (!status.ok) return engineRefusal(status);
  const ready = await claudeReady();
  // The manifest is the engine's, per kind of call. Quick Start has its own: `mb concepts prompt` returns it
  // whether it refuses (no consent) or succeeds, and writes nothing either way.
  let sends = status.data.sends;
  let text: string | null = null;
  if (kind === "quick_start") {
    const made = await runMb(["concepts", "prompt", "-p", p]);
    sends = made.data.sends ?? sends;
    if (prompt === "1") {
      if (!made.ok) return engineRefusal(made);
      text = String(made.data.prompt);
    }
  } else if (prompt === "1") {
    const made = await runMb(["brief", "prompt", "-p", p, "--kind", kind]);
    if (!made.ok) return engineRefusal(made);
    text = String(made.data.prompt);
  }
  return NextResponse.json({
    assist: { state: status.data.assist, paused: status.data.paused, allowed_at: status.data.allowed_at,
      active: status.data.active },
    sends, never: NEVER, prompt: text,
    claude: ready.ok ? { ok: true, version: ready.version } : { ok: false, code: ready.code, message: ready.message },
  });
}
