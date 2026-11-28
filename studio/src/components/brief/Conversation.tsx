"use client";
// The discovery conversation. It is the project's stored turns, so reloading or coming back later shows the
// same thing, on either surface. A message is stored before any call; if no reply comes it stays as the pending
// turn with "Try again". Proposals appear as cards the creator accepts, edits or rejects one at a time.
import { useState } from "react";
import { mb } from "@/lib/client";
import { useToast } from "@/components/ui/Toast";
import type { Board, BriefVersion } from "@/components/board/types";
import { allEntries } from "@/lib/brief";
import { canAsk, whyNot, type AssistInfo } from "@/components/assist/Assist";
import { EntryCard } from "./BriefDocument";

const quiet = "rounded border border-line px-2 py-0.5 text-[11px] text-fg2 hover:text-fg disabled:opacity-50";
const primary = "rounded bg-accent px-3 py-1.5 text-[12px] font-medium text-accent-ink disabled:opacity-50";

export function Conversation({ board, version, info, reload }: {
  board: Board; version: BriefVersion; info: AssistInfo | null; reload: () => void;
}) {
  const toast = useToast();
  const project = board.project.id;
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const ask = canAsk(info);
  const reason = whyNot(info);
  const pending = board.assist.pending_turn;
  const entries = new Map(allEntries(version.body).map((x) => [x.entry.id, x]));
  const lastAsked = [...board.turns].reverse().find((t) => t.speaker === "motionboard" && t.questions.length);
  const skipped = new Set(board.turns.filter((t) => t.speaker === "creator" && (t.kind === "skip" || t.kind === "note")
    && lastAsked && t.seq > lastAsked.seq).map((t) => t.text));

  async function call(payload: Record<string, unknown>) {
    setBusy(true); setError(null);
    const r = await fetch("/api/brief/turn", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ project_id: project, ...payload }) });
    const j = await r.json().catch(() => ({}));
    setBusy(false);
    if (!r.ok) setError(j.message || j.error || "no reply");
    reload();
    return r.ok;
  }
  const send = async () => { const said = text; setText(""); await call({ message: said }); };
  const skip = async (question: number, leave_open: boolean) => {
    const r = await mb("brief_skip", { project, question, leave_open });
    if (!r.ok) toast(r);
    reload();
  };

  return (
    <div data-conversation className="flex min-h-0 flex-col gap-3">
      <div className="space-y-3">
        {board.turns.length === 0 && (
          <div className="rounded border border-dashed border-line p-4 text-[13px] text-fg2">
            Say what this film is about, in your own words. A line is enough to start.
          </div>
        )}
        {board.turns.map((t) => (
          <div key={t.seq} data-turn={t.seq} data-speaker={t.speaker} className={t.speaker === "creator" ? "pl-8" : "pr-8"}>
            <div className="mb-0.5 text-[11px] text-fg3">
              {t.speaker === "creator" ? "You" : "Motionboard"} · turn {t.seq}{t.surface === "chat" ? " · from chat" : ""}
              {t.kind === "skip" ? " · skipped" : t.kind === "note" ? " · left open" : ""}
            </div>
            <div className={`whitespace-pre-wrap rounded-md border border-line p-2.5 text-[13px] ${t.speaker === "creator" ? "bg-s2" : "bg-s1"}`}>
              {t.kind === "skip" || t.kind === "note" ? <span className="text-fg2">{t.text}</span> : t.text}
            </div>
            {t.speaker === "motionboard" && t.questions.map((q, i) => (
              <div key={i} data-question className="mt-1.5 flex flex-wrap items-center gap-2 rounded border border-line bg-s1 p-2 text-[13px]">
                <span className="min-w-0 flex-1">{q.text}</span>
                {t === lastAsked && !skipped.has(q.text) && (
                  <>
                    <button className={quiet} onClick={() => skip(i + 1, false)}>Skip</button>
                    <button className={quiet} onClick={() => skip(i + 1, true)}>Leave this open</button>
                  </>
                )}
              </div>
            ))}
            {t.speaker === "motionboard" && t.kind !== "explore" && t.kind !== "challenge" && t.proposals.length > 0 && (
              <div className="mt-1.5 space-y-1.5" data-proposals>
                <div className="text-[11px] text-fg3">Proposed from this turn. Nothing is yours until you accept it.</div>
                {t.proposals.map((id) => {
                  const x = entries.get(id);
                  return x ? <EntryCard key={id} entry={x.entry} section={x.section} project={project} version={version}
                    editable reload={reload} /> : null;
                })}
              </div>
            )}
            {t.seq === pending && !busy && (
              <div data-pending className="mt-1.5 flex flex-wrap items-center gap-2 text-[12px] text-warn">
                <span>No reply yet. Your message is saved.</span>
                <button className={quiet} disabled={!ask} title={reason || ""} onClick={() => call({ retry: true })}>Try again</button>
              </div>
            )}
          </div>
        ))}
        {busy && <div className="text-[12px] text-fg3">Claude is thinking (up to a few minutes)…</div>}
        {error && <div data-turn-error className="rounded border border-line bg-s1 p-2 text-[12px] text-bad">{error}</div>}
      </div>
      <div className="sticky bottom-0 bg-bg pt-2">
        <textarea data-message rows={3} value={text} disabled={!ask || busy} placeholder={ask ? "Your message" : reason || ""}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey) && text.trim()) send(); }} />
        <div className="mt-1 flex items-center gap-3">
          <button className={primary} disabled={!ask || busy || !text.trim()} onClick={send}>Send</button>
          {!ask && <span data-why-not className="text-[12px] text-fg3">{reason} The brief on the right can be written by hand.</span>}
        </div>
      </div>
    </div>
  );
}
