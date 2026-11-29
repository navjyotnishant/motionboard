"use client";
// Suggestions the creator asks for, inside the brief: one field, the idea, the emotional architecture. A
// suggestion is temporary: it lives in this component's state and is stored nowhere until the creator saves it
// through their own creator path (Add as mine, Save idea, Save as mine). One click is one model call; nothing asks
// on page load. A failed request shows a message and leaves the creator's text exactly as it was.
import { useRef, useState } from "react";
import { mb } from "@/lib/client";
import { useToast } from "@/components/ui/Toast";
import { failureMessage, type Arc, type EmotionSuggestion, type FieldSuggestion, type IdeaSuggestion,
  type SuggestRequest } from "@/lib/suggest";

export type AssistGate = { ok: boolean; why: string | null };
type Ask = SuggestRequest extends infer R ? R extends { project_id: string } ? Omit<R, "project_id"> : never : never;

const quiet = "rounded border border-line px-2 py-0.5 text-[11px] text-fg2 hover:text-fg disabled:opacity-50";
const primary = "rounded bg-accent px-2 py-0.5 text-[11px] font-medium text-accent-ink disabled:opacity-50";
const words = (s: string) => s.replace(/_/g, " ");

export function useSuggestion<T>(project: string) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState<string | null>(null);
  const last = useRef<Ask | null>(null);
  const ask = async (req: Ask) => {
    last.current = req;
    setBusy(true);
    setError(null);
    try {
      const r = await fetch("/api/brief/suggest", { method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ project_id: project, ...req }) });
      const j = await r.json().catch(() => null);
      if (r.ok && j?.suggestion) { setResult(j.suggestion as T); setSent(typeof j.prompt === "string" ? j.prompt : null); }
      else setError(failureMessage(r.status, j));
    } catch {
      setError(failureMessage(0, null));
    } finally {
      setBusy(false);
    }
  };
  return { busy, result, error, sent, ask, regenerate: () => { if (last.current) ask(last.current); },
    discard: () => { setResult(null); setError(null); } };
}

export function AskButton({ gate, busy, label, onClick, name }: {
  gate: AssistGate; busy: boolean; label: string; onClick: () => void; name: string;
}) {
  return (
    <button className={quiet} data-ai={name} disabled={!gate.ok || busy} title={gate.ok ? "One call to Claude; nothing is saved" : gate.why || ""}
      onClick={onClick}>{busy ? "Asking Claude…" : label}</button>
  );
}

const Note = ({ children }: { children: React.ReactNode }) => <div className="text-[11px] text-fg3">{children}</div>;

/** The exact text of the call that produced a suggestion, for the creator to read. */
export function SentPrompt({ text }: { text: string | null }) {
  if (!text) return null;
  return (
    <details data-sent-prompt className="text-[11px] text-fg3">
      <summary className="cursor-pointer hover:text-fg">The exact prompt that was sent</summary>
      <pre className="scroll-thin mt-1 max-h-[260px] overflow-auto whitespace-pre-wrap rounded border border-line bg-bg p-2 font-mono text-[11px] text-fg2">{text}</pre>
    </details>
  );
}

/** A field suggestion below the add row: edit it, add it as yours, put it in the field, regenerate or discard. */
export function FieldSuggestionBox({ s, project, hadText, onPut, onAdded, regenerate, discard, busy, stamp, sent }: {
  s: FieldSuggestion; project: string; hadText: boolean; onPut: (text: string) => void; onAdded: () => void;
  regenerate: () => void; discard: () => void; busy: boolean; stamp?: string; sent: string | null;
}) {
  const toast = useToast();
  const [text, setText] = useState(s.text);
  const [saving, setSaving] = useState(false);
  const [conflict, setConflict] = useState(false);
  // The brief as it was when the suggestion was asked for: a change since then is shown, not silently saved over.
  const add = async (anyway = false) => {
    setSaving(true);
    const r = await mb("brief_set", { project, section: s.section, text: text.trim(),
      kind: s.field_kind || undefined, aspect: s.aspect || undefined, if_updated_at: anyway ? undefined : stamp });
    setSaving(false);
    if (r.ok) { setConflict(false); onAdded(); return; }
    if ((r.data as { conflict?: boolean })?.conflict) setConflict(true); else toast(r);
  };
  return (
    <div data-suggestion={s.section} className="mt-2 space-y-1.5 rounded border border-dashed border-line-strong bg-s2 p-2.5">
      <div className="flex flex-wrap items-center gap-2 text-[11px] text-fg2">
        <span className="rounded-full border border-line px-2 py-0.5">Claude&apos;s suggestion, not saved</span>
        {s.field_kind && <span className="text-fg3">{words(s.field_kind)}</span>}
        {s.aspect && <span className="text-fg3">{s.aspect}</span>}
      </div>
      <textarea data-suggestion-text rows={2} value={text} onChange={(e) => setText(e.target.value)} />
      {s.reasoning && <div className="text-[12px] text-fg2">Why: {s.reasoning}</div>}
      <div className="flex flex-wrap gap-1.5">
        <button className={primary} data-suggestion-add disabled={saving || !text.trim()} onClick={() => add()}>Add as mine</button>
        <button className={quiet} data-suggestion-put disabled={!text.trim()} onClick={() => onPut(text.trim())}>
          {hadText ? "Replace my text in the field" : "Put it in the field"}</button>
        <button className={quiet} data-suggestion-regenerate disabled={busy} onClick={regenerate}>{busy ? "Asking Claude…" : "Regenerate"}</button>
        <button className={quiet} data-suggestion-discard onClick={discard}>Discard</button>
      </div>
      {conflict && (
        <div data-suggestion-conflict className="text-[12px] text-warn">
          The brief changed since this suggestion was made, so nothing was saved. Read the section again, then
          <button className={`${quiet} ml-1.5`} data-suggestion-add-anyway disabled={saving} onClick={() => add(true)}>Add it anyway</button>
        </div>
      )}
      <Note>Nothing is saved until you choose Add as mine. Adding it makes it your entry.</Note>
      <SentPrompt text={sent} />
    </div>
  );
}

/** The project idea: shown, editable, and enhanced on request with the original beside the proposal. */
export function IdeaEditor({ project, idea, stamp, editable, gate, reload }: {
  project: string; idea: string; stamp?: string; editable: boolean; gate: AssistGate; reload: () => void;
}) {
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(idea);
  const [proposal, setProposal] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const sug = useSuggestion<IdeaSuggestion>(project);
  const current = editing ? text : idea;
  const enhance = () => { setProposal(null); sug.ask({ for: "idea", draft: current }); };
  const shown = sug.result ? (proposal ?? sug.result.idea) : null;
  const save = async () => {
    setSaving(true);
    const r = await mb("brief_idea", { project, text: text.trim(), if_updated_at: stamp });
    setSaving(false);
    toast(r);
    if (r.ok) { setEditing(false); reload(); }
  };
  return (
    <div data-idea className="mt-1 space-y-1.5">
      {editing ? (
        <div className="space-y-1.5">
          <textarea data-idea-input rows={3} value={text} onChange={(e) => setText(e.target.value)} placeholder="What the film could be, in your words" />
          <div className="flex flex-wrap gap-1.5">
            <button className={primary} data-idea-save disabled={saving || text.trim() === idea.trim()} onClick={save}>Save idea</button>
            <button className={quiet} onClick={() => { setEditing(false); setText(idea); sug.discard(); }}>Cancel</button>
            <AskButton gate={gate} busy={sug.busy} name="idea" label={text.trim() ? "Enhance idea" : "Suggest an idea"} onClick={enhance} />
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <span data-idea-text>Idea: {idea || <span className="text-fg3">none yet</span>}</span>
          {editable && <button className={quiet} data-idea-edit onClick={() => { setText(idea); setEditing(true); }}>Edit</button>}
          {editable && <AskButton gate={gate} busy={sug.busy} name="idea" label={idea ? "Enhance idea" : "Suggest an idea"} onClick={enhance} />}
        </div>
      )}
      {sug.error && <div data-ai-error className="text-[12px] text-bad">{sug.error}</div>}
      {sug.result && shown !== null && (
        <div data-idea-compare className="grid gap-2 rounded border border-dashed border-line-strong bg-s2 p-2.5 md:grid-cols-2">
          <div>
            <div className="mb-1 text-[11px] font-medium text-fg">{sug.result.original ? "Your idea" : "You have no idea yet"}</div>
            <div data-idea-original className="text-[12px] text-fg2">{sug.result.original || "Claude suggests one below."}</div>
          </div>
          <div>
            <div className="mb-1 text-[11px] font-medium text-fg">{sug.result.original ? "Enhanced, not saved" : "Suggested, not saved"}</div>
            <textarea data-idea-proposal rows={4} value={shown} onChange={(e) => setProposal(e.target.value)} />
          </div>
          <div className="space-y-0.5 text-[12px] text-fg2 md:col-span-2">
            {sug.result.kept && <div>Keeps: {sug.result.kept}</div>}
            {sug.result.changed && <div>Changes: {sug.result.changed}</div>}
            {sug.result.reasoning && <div>Why: {sug.result.reasoning}</div>}
          </div>
          <div className="flex flex-wrap gap-1.5 md:col-span-2">
            <button className={primary} data-idea-use disabled={!shown.trim()} onClick={() => { setText(shown.trim()); setEditing(true); sug.discard(); setProposal(null); }}>Use enhanced idea</button>
            <button className={quiet} data-idea-keep onClick={() => { sug.discard(); setProposal(null); }}>Keep original</button>
            <button className={quiet} data-idea-regenerate disabled={sug.busy} onClick={enhance}>{sug.busy ? "Asking Claude…" : "Regenerate"}</button>
          </div>
          <div className="md:col-span-2"><Note>Using it puts it in the idea field. Nothing changes until you choose Save idea; an approved brief then gets a revision.</Note></div>
          <div className="md:col-span-2"><SentPrompt text={sug.sent} /></div>
        </div>
      )}
    </div>
  );
}

/** A proposed emotional architecture, shown before it reaches the editor. */
export function ArcSuggestion({ s, editorOpen, onUse, regenerate, discard, busy, sent }: {
  s: EmotionSuggestion; editorOpen: boolean; onUse: (arc: Arc) => void; regenerate: () => void; discard: () => void; busy: boolean;
  sent: string | null;
}) {
  const a = s.arc;
  return (
    <div data-arc-suggestion className="space-y-1.5 rounded border border-dashed border-line-strong bg-s2 p-3 text-[12px]">
      <div className="text-[11px] text-fg2"><span className="rounded-full border border-line px-2 py-0.5">Claude&apos;s proposed arc, not saved</span></div>
      {a.start && <div><span className="text-fg3">Starts:</span> {a.start}</div>}
      <ol className="list-decimal space-y-0.5 pl-5">
        {a.stages.map((st, i) => (
          <li key={i} data-arc-stage={st.label}>
            <span className="text-fg">{st.label}</span>{st.peak ? <span className="text-accent"> · peak</span> : null}
            {st.change ? <span className="text-fg2">: {st.change}</span> : null}
            {st.from !== undefined && st.to !== undefined && <span className="text-fg3"> ({st.from} to {st.to} s, a reading, not measured)</span>}
          </li>))}
      </ol>
      {a.resolution && <div><span className="text-fg3">Resolution:</span> {words(a.resolution.type)}{a.resolution.text ? `, ${a.resolution.text}` : ""}</div>}
      {a.aftertaste && <div><span className="text-fg3">Afterwards:</span> {a.aftertaste}</div>}
      {s.reasoning && <div className="text-fg2">Why: {s.reasoning}</div>}
      {s.dropped_times.length > 0 && <Note>Times outside the song segment were left out for stage {s.dropped_times.join(", ")}.</Note>}
      <div className="flex flex-wrap gap-1.5">
        <button className={primary} data-arc-use onClick={() => onUse(a)}>{editorOpen ? "Replace what is in the editor" : "Edit and use"}</button>
        <button className={quiet} data-arc-regenerate disabled={busy} onClick={regenerate}>{busy ? "Asking Claude…" : "Regenerate"}</button>
        <button className={quiet} data-arc-discard onClick={discard}>Discard</button>
      </div>
      <Note>Times are Claude&apos;s reading of the sung lines, not measured section markers. Nothing is saved until you save the arc as yours.</Note>
      <SentPrompt text={sent} />
    </div>
  );
}
