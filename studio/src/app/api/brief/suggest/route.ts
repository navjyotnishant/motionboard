// A suggestion the creator asked for: one brief field, the project idea, or the emotional architecture. The engine
// builds the prompt and checks consent (before the call and again on the reply); the restricted helper carries it;
// the engine checks the answer. Nothing is stored: the creator keeps a suggestion only through their own creator
// path (brief_set, brief_idea, brief_emotion on the bridge). One request is one model call.
import { connection, NextResponse } from "next/server";
import { engineRefusal, failure, previewed } from "@/lib/assisted";
import { runMb } from "@/lib/mb";
import { suggestArgs, SuggestBody } from "@/lib/suggest";

export async function POST(req: Request) {
  await connection();
  const parsed = SuggestBody.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return failure(400, "BAD_REQUEST", parsed.error.issues[0]?.message || "bad request");
  // prompt_only: the exact text a call would send, for the creator to read first. No model is called.
  if (parsed.data.prompt_only) {
    const made = await runMb(suggestArgs(parsed.data));
    return made.ok ? NextResponse.json({ ok: true, prompt: String(made.data.prompt) }) : engineRefusal(made);
  }
  return previewed(suggestArgs(parsed.data));
}
