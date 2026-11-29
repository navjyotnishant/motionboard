"use client";
// Concept directions. Showing them selects nothing. The Director's Recommendation is an argument, with "I agree"
// and "I disagree": neither selects a direction. "Select this direction" is its own control on each card, the
// creator's own act, and can be changed until the brief is approved. There is no draft button here.
import { useEffect, useRef, useState } from "react";
import { mb } from "@/lib/client";
import { useToast } from "@/components/ui/Toast";
import type { Board, Concept } from "@/components/board/types";
import { canAsk, whyNot, type AssistInfo } from "@/components/assist/Assist";
import { challengeLabel } from "@/lib/brief";

const quiet = "rounded border border-line px-2 py-0.5 text-[11px] text-fg2 hover:text-fg disabled:opacity-50";
const primary = "rounded bg-accent px-3 py-1 text-[12px] font-medium text-accent-ink disabled:opacity-50";
const PARTS: [string, string][] = [["approach", "Approach"], ["interpretation", "Interpretation"],
  ["emotional_experience", "Emotional experience"], ["narrative_structure", "Narrative structure"],
  ["visual_hook", "Visual hook"], ["central_metaphor", "Central metaphor"], ["motifs", "Recurring motifs"],
  ["characters", "Characters"], ["environments", "Environments"], ["key_moments", "Key moments"],
  ["visual_language", "Visual language"], ["complexity", "Production complexity"], ["risks", "Risks"],
  ["fit", "Why it fits the brief"]];
const CRITERIA: [string, string][] = [["originality", "Originality"], ["emotional_impact", "Emotional impact"],
  ["storytelling", "Storytelling potential"], ["feasibility", "Production feasibility"]];
const STATUS: Record<Concept["status"], string> = { explored: "Explored", shortlisted: "Shortlisted", rejected: "Rejected",
  selected: "Selected by you" };

export function Concepts({ board, info, reload, focus }: { board: Board; info: AssistInfo | null; reload: () => void;
  focus?: string | null }) {
  const toast = useToast();
  // A challenge named in the link is scrolled into view and marked, once it and the panels above it (the consent
  // question appears when the assist status arrives) have loaded. Once per challenge, so a reload does not jump.
  const shown = !!focus && board.critiques.some((c) => c.id === focus) && info !== null;
  const scrolled = useRef<string | null>(null);
  useEffect(() => {
    if (!shown || scrolled.current === focus) return;
    scrolled.current = focus!;
    requestAnimationFrame(() => document.querySelector(`[data-challenge="${CSS.escape(focus!)}"]`)?.scrollIntoView({ block: "center" }));
  }, [shown, focus]);
  const project = board.project.id;
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [thin, setThin] = useState<string[] | null>(null);
  const [picked, setPicked] = useState<string[]>([]);
  const [reason, setReason] = useState("");
  const ask = canAsk(info);
  const why = whyNot(info);
  const latest = board.conceptSets[board.conceptSets.length - 1];
  const recommended = new Set(board.conceptSets.map((s) => s.recommendation.concept_id).filter(Boolean));
  const title = (id: string) => board.concepts.find((c) => c.id === id)?.title ?? id;

  async function model(name: string, url: string, payload: Record<string, unknown>) {
    setBusy(name); setError(null); setThin(null);
    const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ project_id: project, ...payload }) });
    const j = await r.json().catch(() => ({}));
    setBusy(null);
    if (!r.ok) {
      if (j.data?.thin) setThin(j.data.missing as string[]);
      else setError(j.message || j.error || "it did not work");
    }
    reload();
  }
  async function act(action: string, args: Record<string, unknown>) {
    const r = await mb(action, { project, ...args });
    toast(r);
    reload();
  }

  return (
    <div data-concepts className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <button className={primary} disabled={!ask || !!busy} title={why || ""} onClick={() => model("explore", "/api/brief/concepts", {})}>
          {busy === "explore" ? "Exploring…" : board.concepts.length ? "Explore more directions" : "Explore directions"}
        </button>
        <button className={quiet} disabled={!ask || !!busy || picked.length < 2} onClick={() => { model("combine", "/api/brief/concepts", { combine: picked }); setPicked([]); }}>
          {picked.length >= 2 ? `Combine the ${picked.length} picked` : "Combine picked concepts"}</button>
        <button className={quiet} disabled={!ask || !!busy} onClick={() => model("challenge", "/api/brief/challenge", {})}>Challenge the brief</button>
        {!ask && <span data-why-not className="text-[12px] text-fg3">{why}</span>}
      </div>
      {thin && (
        <div data-thin className="rounded border border-line bg-s1 p-3 text-[13px]">
          <div className="text-warn">The brief is thin. Still missing:</div>
          <ul className="mt-1 list-disc pl-4 text-fg2">{thin.map((m) => <li key={m}>{m}</li>)}</ul>
          <button className={`${quiet} mt-2`} disabled={!ask || !!busy} onClick={() => model("explore", "/api/brief/concepts", { force: true })}>
            Explore anyway</button>
        </div>
      )}
      {error && <div data-concept-error className="rounded border border-line bg-s1 p-2 text-[12px] text-bad">{error}</div>}

      {latest?.recommendation.concept_id && (
        <div data-recommendation className="rounded-md border border-line bg-s1 p-4">
          <div className="text-[13px] font-medium">Director&apos;s Recommendation: {title(latest.recommendation.concept_id)}</div>
          <div className="mt-0.5 text-[11px] text-fg3">An argument, not a decision. Agreeing with it selects nothing.</div>
          {latest.recommendation.summary && <p className="mt-2 text-[13px] text-fg2">{latest.recommendation.summary}</p>}
          <dl className="mt-2 grid gap-2 md:grid-cols-2">
            {CRITERIA.map(([k, label]) => latest.recommendation.criteria?.[k] ? (
              <div key={k}><dt className="text-[11px] text-fg3">{label}</dt><dd className="text-[12px] text-fg2">{latest.recommendation.criteria[k]}</dd></div>) : null)}
          </dl>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <span data-recommendation-state className="text-[12px] text-fg3">
              {latest.recommendation_state === "proposed" ? "Not answered" : latest.recommendation_state === "accepted" ? "You agreed" : `You disagreed${latest.reject_reason ? `: ${latest.reject_reason}` : ""}`}
            </span>
            <button className={quiet} onClick={() => act("concept_recommendation", { set: latest.id, accept: true })}>I agree</button>
            <input className="w-[220px]" placeholder="Why not (optional)" value={reason} onChange={(e) => setReason(e.target.value)} />
            <button className={quiet} onClick={() => { act("concept_recommendation", { set: latest.id, accept: false, reason: reason || undefined }); setReason(""); }}>I disagree</button>
          </div>
        </div>
      )}
      {latest && latest.notes.length > 0 && (
        <ul data-set-notes className="list-disc space-y-0.5 pl-4 text-[12px] text-warn">{latest.notes.map((n) => <li key={n}>{n}</li>)}</ul>
      )}
      {board.concepts.length > 0 && <div className="text-[11px] text-fg3">Whether these are really different or good is a creative judgment Motionboard did not verify.</div>}

      <div className="grid gap-3 lg:grid-cols-2 xl:grid-cols-3">
        {board.concepts.map((c) => (
          <div key={c.id} data-concept={c.title} data-status={c.status} className="flex flex-col rounded-md border bg-s1 p-4"
            style={{ borderColor: c.status === "selected" ? "var(--accent)" : "var(--line)", opacity: c.status === "rejected" ? 0.6 : 1 }}>
            <div className="flex items-start gap-2">
              <div className="min-w-0 flex-1 text-[15px] font-medium">{c.title}</div>
              <label className="flex items-center gap-1 text-[11px] text-fg3"><input type="checkbox" className="w-auto" checked={picked.includes(c.id)}
                onChange={(e) => setPicked(e.target.checked ? [...picked, c.id] : picked.filter((x) => x !== c.id))} />pick</label>
            </div>
            <div className="mt-1 flex flex-wrap gap-1.5 text-[11px]">
              <span data-concept-status className="rounded-full border border-line px-2 py-0.5 text-fg2">{STATUS[c.status]}</span>
              {recommended.has(c.id) && <span data-recommended className="rounded-full border border-line px-2 py-0.5 text-fg2">Recommended</span>}
              <span className="text-fg3">{c.origin === "brief" ? "explored" : c.origin}</span>
            </div>
            <p className="mt-2 text-[13px] text-fg2">{c.premise}</p>
            {c.parents.length > 0 && (
              <div data-parents className="mt-2 text-[12px] text-fg3">From: {c.parents.map((p) => `${title(p.id)}${p.took ? ` (${p.took})` : ""}`).join("; ")}</div>
            )}
            <dl className="mt-2 space-y-1.5">
              {PARTS.map(([k, label]) => {
                const v = c.body[k];
                const shown = Array.isArray(v) ? v.join("; ") : v;
                return shown ? <div key={k}><dt className="text-[11px] text-fg3">{label}</dt><dd className="text-[12px] text-fg2">{shown}</dd></div> : null;
              })}
            </dl>
            {c.reject_reason && <div className="mt-2 text-[12px] text-fg3">Rejected: {c.reject_reason}</div>}
            <div className="mt-3 flex flex-wrap gap-1.5 pt-1">
              {c.status !== "selected" && <button className={primary} data-select onClick={() => act("concept_select", { concept: c.id })}>Select this direction</button>}
              {c.status !== "shortlisted" && <button className={quiet} onClick={() => act("concept_status", { concept: c.id, to: "shortlisted" })}>Shortlist</button>}
              {c.status !== "rejected" && <button className={quiet} onClick={() => act("concept_status", { concept: c.id, to: "rejected" })}>Reject</button>}
              <button className={quiet} disabled={!ask || !!busy} onClick={() => model("alt", "/api/brief/concepts", { combine: [c.id] })}>Ask for alternatives</button>
              <button className={quiet} disabled={!ask || !!busy} onClick={() => model("challenge", "/api/brief/challenge", { about: c.id })}>Challenge this</button>
            </div>
          </div>
        ))}
      </div>
      {board.critiques.filter((c) => c.role === "creative_developer").length > 0 && (
        <div data-challenges className="space-y-2">
          <div className="text-[13px] font-medium">Challenges</div>
          {board.critiques.filter((c) => c.role === "creative_developer").map((c) => (
            <div key={c.id} data-challenge={c.id} data-focused={c.id === focus || undefined}
              className={`rounded border bg-s1 p-3 text-[12px] ${c.id === focus ? "border-accent" : "border-line"}`}>
              <div className="text-fg">{challengeLabel(c.verdict, c.stage)}: {c.summary}</div>
              {c.findings.map((f, i) => <div key={i} className="mt-1 text-fg2">{f.observation} {f.audience_impact} {f.implication} <span className="text-fg">{f.recommendation}</span></div>)}
              <div className="mt-1 text-fg3">A model&apos;s argument for you to weigh. It changed nothing.</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
