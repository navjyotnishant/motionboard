"use client";
// The Creative Brief workspace: conversation on the left, the brief on the right, sources in a drawer, concepts
// on their own tab. It reads the project from the database on load and on change events, so a reload, another
// tab or a chat session all show the same brief, conversation and pending turn.
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { getJson, mb, useEvents } from "@/lib/client";
import { TopBar } from "@/components/ui/TopBar";
import { useToast } from "@/components/ui/Toast";
import type { Board } from "@/components/board/types";
import { approvalBlocks, changeLines, openQuestions, statusLabel, unconfirmed, type Changes } from "@/lib/brief";
import { canAsk, ConsentPanel, useAssist, whyNot } from "@/components/assist/Assist";
import { BriefDocument } from "./BriefDocument";
import { Conversation } from "./Conversation";
import { Concepts } from "./Concepts";

const quiet = "rounded border border-line px-3 py-1 text-[12px] text-fg2 hover:text-fg disabled:opacity-50";
const primary = "rounded bg-accent px-3 py-1 text-[12px] font-medium text-accent-ink disabled:opacity-50";

export function BriefWorkspace({ id }: { id: string }) {
  const toast = useToast();
  const [board, setBoard] = useState<Board | null>(null);
  const [since, setSince] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<"brief" | "concepts">("brief");
  // A link can name the tab and a challenge to show (the dashboard's attention items use this). Read once.
  const [focus, setFocus] = useState<string | null>(null);
  useEffect(() => {
    try {
      const q = new URLSearchParams(window.location.search);
      if (q.get("tab") === "concepts" || q.get("challenge")) setTab("concepts");
      setFocus(q.get("challenge"));
    } catch {}
  }, []);
  const [which, setWhich] = useState<"pending" | "approved">("pending");
  const [panel, setPanel] = useState<"approve" | "changes" | "sources" | "sendback" | null>(null);
  const [note, setNote] = useState("");
  const [tick, setTick] = useState(0);
  const load = useCallback(() => {
    getJson<Board>(`/api/projects/${id}`).then((b) => { setBoard(b); setError(null); setSince((s) => s ?? b.seq); })
      .catch((e) => setError(String(e)));
  }, [id]);
  useEffect(() => { load(); }, [load]);
  useEvents(since, () => { load(); setTick((t) => t + 1); });
  const reload = useCallback(() => { load(); setTick((t) => t + 1); }, [load]);
  const { info, reload: reloadAssist } = useAssist(board?.project.id ?? null, "discover", tick);

  if (error) return <div className="p-6 text-bad">{error}</div>;
  if (!board) return <div className="p-6 text-fg3">Loading…</div>;
  const pid = board.project.id;
  const b = board.brief;
  const act = async (action: string, args: Record<string, unknown> = {}) => {
    const r = await mb(action, { project: pid, ...args });
    toast(r);
    reload();
    return r;
  };

  if (!b.led) {
    return (
      <div className="flex h-full flex-col">
        <TopBar title={`${board.project.title} · Creative Brief`}><Link className={quiet} href={`/p/${pid}`}>Board</Link></TopBar>
        <main className="p-6">
          <div data-no-brief className="mx-auto max-w-xl rounded-md border border-dashed border-line p-10 text-center text-fg2">
            <p>This project has no creative brief. A brief says what the film is for, who it is for and what it must feel like, before anything is designed or drafted. It is optional.</p>
            <button className={`${primary} mt-4`} onClick={() => act("brief_start")}>Start a creative brief</button>
          </div>
        </main>
      </div>
    );
  }

  const shown = which === "approved" && b.approved ? b.approved : b.pending ?? b.approved!;
  const editable = shown === b.pending || !b.pending; // the approved version is edited only by opening a revision
  const blocks = b.pending ? approvalBlocks(b.pending.body) : [];
  const open = openQuestions(shown.body);
  const loose = unconfirmed(shown.body);
  const art = board.artDirection.approved ?? board.artDirection.pending;

  return (
    <div className="flex h-full flex-col" data-brief-workspace>
      <TopBar title={`${board.project.title} · Creative Brief`}>
        <span data-brief-status className="rounded-full border border-line px-2.5 py-1 text-[12px]">{statusLabel(b.pending ?? b.approved)}</span>
        {b.approved && b.pending && (
          <span className="flex overflow-hidden rounded border border-line text-[12px]">
            {(["pending", "approved"] as const).map((w) => (
              <button key={w} onClick={() => setWhich(w)} className={`px-2 py-1 ${shown === (w === "pending" ? b.pending : b.approved) ? "bg-s3 text-fg" : "text-fg3"}`}>
                {w === "pending" ? `Revision v${b.pending!.version}` : `Approved v${b.approved!.version}`}</button>))}
          </span>
        )}
        {b.pending?.status === "draft" && <button className={quiet} onClick={() => act("brief_submit")}>Submit for review</button>}
        {b.pending?.status === "in_review" && <button className={quiet} onClick={() => setPanel(panel === "sendback" ? null : "sendback")}>Send back</button>}
        {b.pending && <button className={primary} data-approve onClick={() => setPanel(panel === "approve" ? null : "approve")}>Approve…</button>}
        <button className={quiet} onClick={() => setPanel(panel === "changes" ? null : "changes")}>What changed</button>
        <button className={quiet} onClick={() => setPanel(panel === "sources" ? null : "sources")}>Sources</button>
        <Link className={quiet} href={`/p/${pid}`}>Board</Link>
      </TopBar>

      {panel === "approve" && b.pending && (
        <div data-approve-panel className="border-b border-line bg-s1 p-4 text-[13px]">
          <div className="font-medium">Approve version {b.pending.version}?</div>
          {blocks.length > 0 ? (
            <ul className="mt-1 list-disc pl-4 text-bad" data-approve-blocks>{blocks.map((x) => <li key={x}>{x}</li>)}</ul>
          ) : <div className="mt-1 text-fg2">Your intention and the intended audience experience are confirmed. Everything else may stay open.</div>}
          <div className="mt-2 text-fg2" data-approve-open>
            {loose.length} entr{loose.length === 1 ? "y is" : "ies are"} not confirmed by you and {open.length} question{open.length === 1 ? " is" : "s are"} still open.
            Approving changes none of them: a reading stays a reading.
          </div>
          <div className="mt-3 flex gap-2">
            <button className={primary} data-approve-confirm disabled={blocks.length > 0} onClick={async () => { const r = await act("brief_approve"); if (r.ok) setPanel(null); }}>Approve this brief</button>
            <button className={quiet} onClick={() => setPanel(null)}>Not yet</button>
            {!b.approved && <button className={quiet} data-discard onClick={async () => { const r = await act("brief_discard"); if (r.ok) setPanel(null); }}>Discard the draft brief</button>}
          </div>
        </div>
      )}
      {panel === "sendback" && (
        <div className="flex gap-2 border-b border-line bg-s1 p-4">
          <input placeholder="What to change" value={note} onChange={(e) => setNote(e.target.value)} />
          <button className={quiet} disabled={!note.trim()} onClick={async () => { await act("brief_send_back", { note }); setNote(""); setPanel(null); }}>Send back to draft</button>
        </div>
      )}
      {panel === "changes" && (
        <div data-changes className="border-b border-line bg-s1 p-4 text-[12px] text-fg2">
          <div className="mb-1 font-medium text-fg">Version {shown.version} against the one before it</div>
          {changeLines(shown.changes as Changes).length === 0 ? "No changes." :
            <ul className="list-disc space-y-0.5 pl-4">{changeLines(shown.changes as Changes).map((l, i) => <li key={i}>{l}</li>)}</ul>}
        </div>
      )}
      {panel === "sources" && (
        <div data-sources className="border-b border-line bg-s1 p-4 text-[12px] text-fg2">
          <div className="mb-1 font-medium text-fg">Sources: what was supplied and what was measured. Nothing here is an interpretation.</div>
          {!board.sources?.measured?.length && <div>The song has not been measured yet.</div>}
          <ul className="space-y-0.5">
            {board.sources?.measured?.filter((m) => m.name !== "line_times").map((m) => (
              <li key={m.name}><span className="text-fg">{m.name.replace(/_/g, " ")}</span>: {typeof m.value === "object" ? JSON.stringify(m.value) : String(m.value)} <span className="text-fg3">(measured: {m.how})</span></li>))}
            {board.sources?.derived?.map((d) => (
              <li key={d.name}><span className="text-fg">{d.name.replace(/_/g, " ")}</span>: {JSON.stringify(d.value)} <span className="text-fg3">(derived from {d.from})</span></li>))}
          </ul>
          <div className="mt-2 text-fg3" data-not-measured>Not measured: {(board.sources?.not_measured ?? ["song sections and their boundaries"]).join("; ")}. Sections are not measured.</div>
        </div>
      )}

      <div className="flex items-center gap-3 border-b border-line px-4 py-2 text-[12px]">
        <span className="flex overflow-hidden rounded border border-line">
          {(["brief", "concepts"] as const).map((t) => (
            <button key={t} data-tab={t} onClick={() => setTab(t)} className={`px-3 py-1 ${tab === t ? "bg-s3 text-fg" : "text-fg3 hover:bg-s2"}`}>
              {t === "brief" ? "Brief" : `Concepts${board.concepts.length ? ` (${board.concepts.length})` : ""}`}</button>))}
        </span>
        <span className="text-fg3" data-open-summary>{open.length} open question{open.length === 1 ? "" : "s"} · {loose.length} not confirmed by you</span>
        {art && (
          <span data-bible-link className="ml-auto text-fg3">
            Art direction v{art.version} {art.brief_version ? `was built on brief v${art.brief_version}` : "was made without a brief"}
            {art.brief_newer ? ". A newer brief is approved; nothing was changed." : ""}
          </span>
        )}
      </div>

      <main className="scroll-thin min-h-0 flex-1 overflow-y-auto p-4">
        <div className="mx-auto max-w-[1400px] space-y-4">
          <ConsentPanel project={pid} kind="discover" info={info} what="creative discovery" briefPrompts onChange={() => { reloadAssist(); reload(); }} />
          {tab === "brief" ? (
            <div className="grid gap-6 lg:grid-cols-2">
              <Conversation board={board} version={b.pending ?? shown} info={info} reload={reload} />
              <div>
                {!editable && <div className="mb-2 text-[12px] text-fg3">This is the approved version. Edits are made on the revision.</div>}
                {shown === b.approved && !b.pending && <div className="mb-2 text-[12px] text-fg3">Approved. Any change you make opens a revision; this version stays in force until you approve it.</div>}
                <BriefDocument board={board} version={shown} editable={editable} reload={reload} gate={{ ok: canAsk(info), why: whyNot(info) }} />
              </div>
            </div>
          ) : <Concepts board={board} info={info} reload={reload} focus={focus} />}
        </div>
      </main>
    </div>
  );
}
