"use client";
// Consent for AI-assisted work, shared by Creative Discovery and Quick Start. One state per project: the same
// `project_assist` row the command line and the chat skills use, changed only through `mb assist`. The panel
// blocks assisted controls until the creator answers; the bar keeps "what is sent" in view afterwards.
import { useCallback, useEffect, useState } from "react";
import { mb } from "@/lib/client";
import { useToast } from "@/components/ui/Toast";
import { PROMPT_CHOICES } from "@/lib/suggest";

export type Kind = "discover" | "concepts" | "challenge" | "quick_start";
export type AssistInfo = {
  assist: { state: "not_asked" | "allowed" | "declined"; paused: boolean; allowed_at: string | null; active: boolean };
  sends: { content: string; sent: boolean; note?: string }[];
  never: string[];
  filtered: string;
  limits: string;
  caution: string;
  prompt: string | null;
  claude: { ok: boolean; code?: string; message?: string; version?: string };
};

export function useAssist(project: string | null, kind: Kind, tick = 0) {
  const [info, setInfo] = useState<AssistInfo | null>(null);
  const reload = useCallback(() => {
    if (!project) return;
    fetch(`/api/assist/sends?project_id=${project}&kind=${kind}`, { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null)).then((j) => j && setInfo(j)).catch(() => {});
  }, [project, kind]);
  useEffect(() => { reload(); }, [reload, tick]);
  return { info, reload };
}

/** A call can be made only with active consent and a command that passed its restriction checks. */
export const canAsk = (info: AssistInfo | null) => !!info && info.assist.active && info.claude.ok;
export function whyNot(info: AssistInfo | null): string | null {
  if (!info) return "Checking…";
  if (!info.claude.ok) return info.claude.message || "Claude is not available.";
  if (info.assist.state === "not_asked") return "Answer the question above first.";
  if (info.assist.state === "declined") return "You chose to write by hand. You can allow Claude for this project above.";
  if (info.assist.paused) return "Claude is paused for this project.";
  return null;
}

const primary = "rounded bg-accent px-3 py-1.5 text-[12px] font-medium text-accent-ink disabled:opacity-50";
const quiet = "rounded border border-line px-3 py-1.5 text-[12px] text-fg2 hover:text-fg disabled:opacity-50";

function Manifest({ info }: { info: AssistInfo }) {
  const sent = info.sends.filter((s) => s.sent);
  return (
    <div className="grid gap-4 md:grid-cols-2" data-manifest>
      <div>
        <div className="mb-1 text-[12px] font-medium text-fg">What is sent</div>
        <ul className="list-disc space-y-0.5 pl-4 text-[12px] text-fg2">
          {sent.map((s) => <li key={s.content}>{s.content}{s.note ? ` (${s.note})` : ""}</li>)}
        </ul>
      </div>
      <div>
        <div className="mb-1 text-[12px] font-medium text-fg">What is never sent</div>
        <ul data-never className="list-disc space-y-0.5 pl-4 text-[12px] text-fg2">
          {info.never.map((s) => <li key={s}>{s}</li>)}
        </ul>
      </div>
      <div data-filtered className="text-[12px] md:col-span-2">
        <div className="mb-1 font-medium text-fg">Filtered from your text, where it can be recognised</div>
        <p className="text-fg2">{info.filtered}</p>
        <p data-limits className="mt-1 text-fg2">{info.limits}</p>
      </div>
      <div data-caution className="text-[12px] md:col-span-2">
        <div className="mb-1 font-medium text-fg">Keep out of your text</div>
        <p className="text-fg2">{info.caution}</p>
      </div>
    </div>
  );
}

export function ConsentPanel({ project, kind, info, onChange, what, briefPrompts = false }: {
  project: string; kind: Kind; info: AssistInfo | null; onChange: () => void; what: string; briefPrompts?: boolean;
}) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  if (!info) return null;
  const act = async (action: "allow" | "decline" | "pause" | "resume") => {
    setBusy(true);
    const r = await mb("assist", { project, action });
    setBusy(false);
    if (!r.ok) toast(r);
    onChange();
  };
  if (info.assist.state === "allowed") return <AssistBar project={project} kind={kind} info={info} onChange={onChange} briefPrompts={briefPrompts} />;
  const declined = info.assist.state === "declined";
  return (
    <div data-consent className="rounded-md border border-line-strong bg-s1 p-4">
      <div className="text-[15px] font-medium">
        {declined ? "You are writing this by hand" : `Use your own Claude for ${what}?`}
      </div>
      <p className="mt-1 text-[13px] text-fg2">
        {what[0].toUpperCase() + what.slice(1)} uses the Claude command on this Mac: one call per request, counted
        against your Claude plan. It runs with no tools and cannot read your files. Nothing is sent until you allow it,
        and one answer covers this project everywhere: the Studio, the command line and chat.
      </p>
      <div className="mt-3"><Manifest info={info} /></div>
      {!info.claude.ok && <p data-claude-off className="mt-3 text-[12px] text-warn">{info.claude.message}</p>}
      <div className="mt-4 flex flex-wrap gap-2">
        <button className={primary} disabled={busy} onClick={() => act("allow")}>Allow for this project</button>
        {!declined && <button className={quiet} disabled={busy} onClick={() => act("decline")}>
          Not now, I will write it myself</button>}
      </div>
    </div>
  );
}

export function AssistBar({ project, kind, info, onChange, briefPrompts = false }: {
  project: string; kind: Kind; info: AssistInfo; onChange: () => void; briefPrompts?: boolean;
}) {
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [prompt, setPrompt] = useState<string | null>(null);
  const [choice, setChoice] = useState("discover");
  const act = async (action: "pause" | "resume" | "decline") => {
    const r = await mb("assist", { project, action });
    if (!r.ok) toast(r);
    onChange();
  };
  const showPrompt = async () => {
    // A suggestion's prompt comes from the same engine command a suggestion uses, with no model call.
    const pick = briefPrompts ? PROMPT_CHOICES.find((c) => c.value === choice) : undefined;
    const r = pick?.req
      ? await fetch("/api/brief/suggest", { method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ project_id: project, ...pick.req, prompt_only: true }) })
      : await fetch(`/api/assist/sends?project_id=${project}&kind=${kind}&prompt=1`, { cache: "no-store" });
    const j = await r.json();
    setPrompt(r.ok ? j.prompt : `Nothing to show yet: ${j.message || j.error}`);
  };
  return (
    <div data-assist-bar className="rounded-md border border-line bg-s1 p-3 text-[12px]">
      <div className="flex flex-wrap items-center gap-2">
        <span className="flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full" style={{ background: info.assist.paused ? "var(--warn)" : "var(--ok)" }} />
          {info.assist.paused ? "Claude is paused for this project" : "Claude is allowed for this project"}
        </span>
        <span className="text-fg3">Sent: text and numbers only. Never audio, images or media. Recognisable local paths are filtered; keep passwords and keys out of your text.</span>
        <span className="ml-auto flex flex-wrap gap-2">
          <button className={quiet} onClick={() => setOpen(!open)}>{open ? "Hide what is sent" : "What is sent"}</button>
          {briefPrompts && (
            <select data-prompt-choice className="w-auto text-[12px]" value={choice} onChange={(e) => { setChoice(e.target.value); setPrompt(null); }}>
              {PROMPT_CHOICES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
            </select>
          )}
          <button className={quiet} data-show-prompt onClick={showPrompt}>Show the complete prompt</button>
          {info.assist.paused
            ? <button className={quiet} onClick={() => act("resume")}>Resume</button>
            : <button className={quiet} onClick={() => act("pause")}>Pause</button>}
          <button className={quiet} onClick={() => act("decline")}>Stop using Claude for this project</button>
        </span>
      </div>
      {!info.claude.ok && <p data-claude-off className="mt-2 text-warn">{info.claude.message}</p>}
      {open && <div className="mt-3"><Manifest info={info} /></div>}
      {prompt !== null && (
        <div className="mt-3">
          <div className="mb-1 flex items-center justify-between text-fg3">
            <span>The exact text of the next call</span>
            <button className="hover:text-fg" onClick={() => setPrompt(null)}>Close</button>
          </div>
          <pre data-prompt className="scroll-thin max-h-[320px] overflow-auto whitespace-pre-wrap rounded border border-line bg-bg p-3 font-mono text-[11px] text-fg2">{prompt}</pre>
        </div>
      )}
    </div>
  );
}
