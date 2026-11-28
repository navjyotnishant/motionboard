// One exchange of the discovery conversation. The creator's message is stored first (`mb brief turn`), so it is
// never lost: whatever happens next (no consent, no Claude, a failed or unusable reply) it stays as the pending
// turn, and `retry` answers it again without storing a new one. Only `mb` writes.
import { connection } from "next/server";
import { z } from "zod";
import { assisted, engineRefusal, failure } from "@/lib/assisted";
import { runMb } from "@/lib/mb";

const TOPICS = ["intent", "emotion", "story", "visual", "audience", "boundaries", "concepts", "other"] as const;
const Body = z.object({
  project_id: z.string().regex(/^[0-9A-Za-z]{4,40}$/),
  message: z.string().min(1).max(4000).optional(),
  topic: z.enum(TOPICS).optional(),
  retry: z.boolean().optional(),
});

export async function POST(req: Request) {
  await connection();
  const parsed = Body.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return failure(400, "BAD_REQUEST", parsed.error.issues[0]?.message || "bad request");
  const { project_id: p, message, topic, retry } = parsed.data;
  if (!message && !retry) return failure(400, "BAD_REQUEST", "give a message, or retry");
  if (message && !retry) {
    const said = await runMb(["brief", "turn", "-p", p, "--text", message, ...(topic ? ["--topic", topic] : [])]);
    if (!said.ok) return engineRefusal(said);
  }
  return assisted(["brief", "prompt", "-p", p, "--kind", "discover"],
    (prompt) => ["brief", "ingest", "-p", p, "--kind", "discover", "--reply-to", String(prompt.data.reply_to)]);
}
