"use client";
// The brief as a document: twelve sections, every entry with a provenance chip in words (never colour alone).
// Accepting, editing, rejecting and resolving are the creator's own clicks on that entry, one entry at a time:
// there is no "accept all". Every change goes through `mb brief ...`; the engine opens a revision when the
// brief is approved, so the approved version is never edited here.
import { useState } from "react";
import { mb } from "@/lib/client";
import { useToast } from "@/components/ui/Toast";
import type { Board, BriefVersion } from "@/components/board/types";
import { arcLayout, ASPECTS, entriesOf, ENTRY_SECTIONS, grouped, isStage, KINDS, PROVENANCE, SECTIONS, textOf, TITLES,
  type Entry, type Section } from "@/lib/brief";
import { FIELD_SECTIONS, type Arc, type EmotionSuggestion, type FieldSection, type FieldSuggestion } from "@/lib/suggest";
import { ArcSuggestion, AskButton, FieldSuggestionBox, IdeaEditor, useSuggestion, type AssistGate } from "./Suggest";

const quiet = "rounded border border-line px-2 py-0.5 text-[11px] text-fg2 hover:text-fg disabled:opacity-50";
const primary = "rounded bg-accent px-2 py-0.5 text-[11px] font-medium text-accent-ink disabled:opacity-50";
const words = (s: string) => s.replace(/_/g, " ");

export function Chip({ provenance }: { provenance: Entry["provenance"] }) {
  const p = PROVENANCE[provenance];
  return (
    <span data-provenance={provenance} className="inline-flex items-center gap-1 rounded-full border border-line px-2 py-0.5 text-[11px] text-fg2">
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: p.tone }} />{p.label}
    </span>
  );
}

export function EntryCard({ entry, section, project, version, editable, reload, question }: {
  entry: Entry; section: Section; project: string; version: BriefVersion; editable: boolean; reload: () => void;
  question?: string;
}) {
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(textOf(entry));
  const [busy, setBusy] = useState(false);
  const stamp = version.status === "approved" ? undefined : version.updated_at;
  const act = async (action: string, args: Record<string, unknown> = {}) => {
    setBusy(true);
    const r = await mb(action, { project, entry: entry.id, if_updated_at: stamp, ...args });
    setBusy(false);
    if (!r.ok) toast(r);
    reload();
    return r;
  };
  const model = entry.provenance === "inferred" || entry.provenance === "recommended";
  const rejected = entry.provenance === "rejected";
  return (
    <div data-entry={entry.id} data-section={section} className={`rounded border border-line bg-s1 p-2.5 ${rejected ? "opacity-60" : ""}`}>
      <div className="flex flex-wrap items-center gap-2">
        <Chip provenance={entry.provenance} />
        {entry.kind && <span className="text-[11px] text-fg3">{words(entry.kind)}</span>}
        {entry.aspect && <span className="text-[11px] text-fg3">{entry.aspect}</span>}
        {isStage(entry) && entry.peak && <span className="text-[11px] text-accent">peak</span>}
        {entry.resolved && <span className="text-[11px] text-ok">resolved</span>}
        {typeof entry.turn === "number" && <span className="text-[11px] text-fg3">from turn {entry.turn}</span>}
      </div>
      {editing ? (
        <div className="mt-2 flex gap-2">
          <textarea rows={2} value={text} onChange={(e) => setText(e.target.value)} />
          <div className="flex flex-col gap-1">
            <button className={primary} disabled={busy || !text.trim()} onClick={async () => {
              const r = await act("brief_edit", { text }); if (r.ok) setEditing(false); }}>Save as mine</button>
            <button className={quiet} onClick={() => { setEditing(false); setText(textOf(entry)); }}>Cancel</button>
          </div>
        </div>
      ) : (
        <div className="mt-1.5 text-[13px] text-fg">{textOf(entry)}{isStage(entry) && entry.change ? <span className="text-fg2">. {entry.change}</span> : null}</div>
      )}
      {question && <div className="mt-1 text-[11px] text-fg3">Asked: {question}</div>}
      {model && entry.reasoning && (
        <div className="mt-1 text-[12px] text-fg2">Why: {entry.reasoning}{entry.confidence ? ` Confidence: ${entry.confidence}.` : ""}</div>
      )}
      {entry.reject_reason && <div className="mt-1 text-[12px] text-fg3">Reason: {entry.reject_reason}</div>}
      {editable && !editing && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {(model || rejected) && <button className={primary} disabled={busy} onClick={() => act("brief_confirm")}>Accept</button>}
          <button className={quiet} disabled={busy} onClick={() => setEditing(true)}>Edit</button>
          {!rejected && <button className={quiet} disabled={busy} onClick={() => act("brief_reject")}>Reject</button>}
          {section === "open_questions" && !entry.resolved && (
            <button className={quiet} disabled={busy} onClick={() => act("brief_resolve")}>Resolve</button>)}
          <button className={quiet} disabled={busy} onClick={() => act("brief_remove")}>Remove</button>
        </div>
      )}
    </div>
  );
}

function AddEntry({ section, project, reload, gate, stamp }: { section: Section; project: string; reload: () => void; gate: AssistGate; stamp?: string }) {
  const toast = useToast();
  const [text, setText] = useState("");
  const sug = useSuggestion<FieldSuggestion>(project);
  const [askedAt, setAskedAt] = useState<string | undefined>(undefined);
  const suggestable = (FIELD_SECTIONS as readonly string[]).includes(section);
  const ask = () => { setAskedAt(stamp); sug.ask({ for: "field", section: section as FieldSection, kind: (kind || undefined) as never,
    aspect: (aspect || undefined) as never, draft: text.trim() || undefined }); };
  const kinds = KINDS[section];
  const aspects = ASPECTS[section];
  const [kind, setKind] = useState(kinds?.[0] ?? "");
  const [aspect, setAspect] = useState(section === "audience" ? "experience" : "");
  const add = async () => {
    const r = await mb("brief_set", { project, section, text, kind: kind || undefined, aspect: aspect || undefined });
    if (!r.ok) toast(r); else setText("");
    reload();
  };
  return (
    <div className="mt-2 flex flex-wrap items-center gap-2" data-add={section}>
      <input className="min-w-[200px] flex-1" value={text} placeholder="Add this in your own words" onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" && text.trim()) add(); }} />
      {kinds && <select className="w-auto" value={kind} onChange={(e) => setKind(e.target.value)}>
        {kinds.map((k) => <option key={k} value={k}>{words(k)}</option>)}</select>}
      {aspects && <select className="w-auto" value={aspect} onChange={(e) => setAspect(e.target.value)}>
        <option value="">no aspect</option>{aspects.map((k) => <option key={k} value={k}>{k}</option>)}</select>}
      <button className={quiet} disabled={!text.trim()} onClick={add}>Add as mine</button>
      {suggestable && <AskButton gate={gate} busy={sug.busy} name={section} label={text.trim() ? "AI enhance" : "AI suggest"} onClick={ask} />}
      {sug.error && <div data-ai-error className="basis-full text-[12px] text-bad">{sug.error}</div>}
      {sug.result && (
        <div className="basis-full">
          <FieldSuggestionBox key={sug.result.text} s={sug.result} project={project} hadText={!!text.trim()} busy={sug.busy}
            onPut={(t) => { setText(t); sug.discard(); }} regenerate={() => { setAskedAt(stamp); sug.regenerate(); }} discard={sug.discard}
            stamp={askedAt} sent={sug.sent}
            onAdded={() => { if (text.trim() && sug.result) setText(""); sug.discard(); reload(); }} />
        </div>
      )}
    </div>
  );
}

/** Stages above the measured loudness curve. The curve carries no markers, labels or boundaries of any kind. */
export function EmotionStrip({ board, body }: { board: Board; body: BriefVersion["body"] }) {
  const p = board.project;
  const duration = p.segment_start !== null && p.segment_end !== null ? p.segment_end - p.segment_start : null;
  const stages = arcLayout(body, duration);
  const curve = board.analysis?.loudness ?? [];
  const points = curve.map((v, i) => `${(i / Math.max(1, curve.length - 1)) * 100},${30 - v * 28}`).join(" ");
  return (
    <div data-emotion-strip className="rounded border border-line bg-s1 p-3">
      <div className="relative h-9" data-stage-row>
        {stages.length === 0 && <div className="text-[12px] text-fg3">No stages yet.</div>}
        {stages.map((s) => (
          <div key={s.id} data-stage={s.label} title={s.timeLabel} className="absolute top-0 flex h-9 flex-col justify-center overflow-hidden rounded border border-line bg-s2 px-1.5"
            style={{ left: `${s.left}%`, width: `${s.width}%`, borderColor: s.peak ? "var(--accent)" : undefined }}>
            <span className="truncate text-[12px] text-fg">{s.label}{s.peak ? " · peak" : ""}</span>
            <span className="truncate text-[10px] text-fg3">{PROVENANCE[s.provenance].label} · {s.timeLabel}</span>
          </div>
        ))}
      </div>
      <div className="mt-2">
        <div className="mb-1 text-[11px] text-fg3">measured loudness{curve.length ? "" : ": the song is not analysed yet"}</div>
        <svg data-loudness viewBox="0 0 100 30" preserveAspectRatio="none" className="h-10 w-full">
          {points && <polyline points={points} fill="none" stroke="var(--text-3)" strokeWidth="0.6" vectorEffect="non-scaling-stroke" />}
        </svg>
        <div className="text-[11px] text-fg3">Song sections are not measured. A stage&apos;s time range is yours when you set it; otherwise it is Motionboard&apos;s reading.</div>
      </div>
    </div>
  );
}

function ArcEditor({ project, body, reload, seed, onOpen, stamp }: {
  project: string; body: BriefVersion["body"]; reload: () => void; seed?: Arc | null; onOpen?: (open: boolean) => void;
  stamp?: string;
}) {
  const toast = useToast();
  const [conflict, setConflict] = useState(false);
  const em = body.emotion || {};
  const [open, setOpenState] = useState(!!seed);
  const setOpen = (o: boolean) => { setOpenState(o); onOpen?.(o); };
  const [start, setStart] = useState<string>(seed ? seed.start || "" : em.start?.text || "");
  const [stages, setStages] = useState<{ label: string; from: string; to: string; change: string; peak: boolean }[]>(
    seed ? seed.stages.map((s) => ({ label: s.label, from: s.from?.toString() ?? "", to: s.to?.toString() ?? "", change: s.change || "", peak: !!s.peak }))
      : ((em.stages as Entry[]) || []).map((s) => ({ label: s.label || "", from: s.from?.toString() ?? "", to: s.to?.toString() ?? "",
        change: s.change || "", peak: !!s.peak })));
  const [resolution, setResolution] = useState<string>(seed ? seed.resolution?.type || "" : em.resolution?.type || "");
  const [resText, setResText] = useState<string>(seed ? seed.resolution?.text || "" : em.resolution?.entry?.text || "");
  const [after, setAfter] = useState<string>(seed ? seed.aftertaste || "" : em.aftertaste?.text || "");
  const set = (i: number, patch: Partial<(typeof stages)[number]>) =>
    setStages(stages.map((s, j) => (j === i ? { ...s, ...patch } : patch.peak ? { ...s, peak: false } : s)));
  const save = async (anyway = false) => {
    const arc = {
      ...(start.trim() ? { start: start.trim() } : {}),
      stages: stages.filter((s) => s.label.trim()).map((s) => ({ label: s.label.trim(),
        ...(s.from !== "" ? { from: Number(s.from) } : {}), ...(s.to !== "" ? { to: Number(s.to) } : {}),
        ...(s.change.trim() ? { change: s.change.trim() } : {}), ...(s.peak ? { peak: true } : {}) })),
      ...(resolution ? { resolution: { type: resolution, ...(resText.trim() ? { text: resText.trim() } : {}) } } : {}),
      ...(after.trim() ? { aftertaste: after.trim() } : {}),
    };
    // A suggested arc is checked against the brief as it was when it was asked for.
    const r = await mb("brief_emotion", { project, arc, if_updated_at: anyway ? undefined : stamp });
    if (!r.ok && (r.data as { conflict?: boolean })?.conflict) { setConflict(true); return; }
    toast(r);
    if (r.ok) { setConflict(false); setOpen(false); }
    reload();
  };
  if (!open) return <button className={quiet} data-arc-edit onClick={() => setOpen(true)}>Set the emotional architecture</button>;
  return (
    <div data-arc-editor className="space-y-2 rounded border border-line bg-s1 p-3">
      {seed && <div data-arc-from-suggestion className="text-[11px] text-fg2">Started from Claude&apos;s proposed arc. Edit anything; times are its reading, not measured. Nothing is saved until you save it as yours.</div>}
      <label className="block text-[12px] text-fg3">Where the feeling starts
        <input value={start} onChange={(e) => setStart(e.target.value)} placeholder="longing" /></label>
      {stages.map((s, i) => (
        <div key={i} className="flex flex-wrap items-center gap-2">
          <input className="w-[140px]" placeholder="the emotion" value={s.label} onChange={(e) => set(i, { label: e.target.value })} />
          <input className="w-[70px]" placeholder="from s" value={s.from} onChange={(e) => set(i, { from: e.target.value })} />
          <input className="w-[70px]" placeholder="to s" value={s.to} onChange={(e) => set(i, { to: e.target.value })} />
          <input className="min-w-[160px] flex-1" placeholder="what changes here" value={s.change} onChange={(e) => set(i, { change: e.target.value })} />
          <label className="flex items-center gap-1 text-[12px] text-fg2"><input type="radio" className="w-auto" checked={s.peak}
            onChange={() => set(i, { peak: true })} />peak</label>
          <button className={quiet} onClick={() => setStages(stages.filter((_, j) => j !== i))}>Remove</button>
        </div>
      ))}
      <button className={quiet} onClick={() => setStages([...stages, { label: "", from: "", to: "", change: "", peak: false }])}>Add a stage</button>
      <div className="flex flex-wrap gap-2">
        <select className="w-auto" value={resolution} onChange={(e) => setResolution(e.target.value)}>
          <option value="">how it resolves</option><option value="resolved">resolved</option>
          <option value="unresolved">deliberately unresolved</option><option value="open">open</option></select>
        <input className="min-w-[160px] flex-1" placeholder="in a few words" value={resText} onChange={(e) => setResText(e.target.value)} />
      </div>
      <label className="block text-[12px] text-fg3">What is left afterwards
        <input value={after} onChange={(e) => setAfter(e.target.value)} placeholder="a quiet relief" /></label>
      <div className="flex gap-2">
        <button className={primary} onClick={() => save()}>Save as mine</button>
        <button className={quiet} onClick={() => setOpen(false)}>Cancel</button>
      </div>
      {conflict && (
        <div data-arc-conflict className="text-[12px] text-warn">
          The brief changed since this arc was suggested, so nothing was saved.
          <button className={`${quiet} ml-1.5`} data-arc-save-anyway onClick={() => save(true)}>Save it anyway</button>
        </div>
      )}
      <div className="text-[11px] text-fg3">Saving replaces the arc with what is written here, as your decision. One mood alone is kept as a start.</div>
    </div>
  );
}

/** The arc editor, and a proposed arc from Claude that the creator can load into it. */
function ArcBlock({ project, body, reload, gate, stamp }: { project: string; body: BriefVersion["body"]; reload: () => void; gate: AssistGate; stamp?: string }) {
  const sug = useSuggestion<EmotionSuggestion>(project);
  const [askedAt, setAskedAt] = useState<string | undefined>(undefined);
  const [seed, setSeed] = useState<Arc | null>(null);
  const [round, setRound] = useState(0);
  const [editorOpen, setEditorOpen] = useState(false);
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <ArcEditor key={round} project={project} body={body} seed={seed} reload={reload} stamp={seed ? askedAt : undefined}
          onOpen={(o) => { setEditorOpen(o); if (!o && seed) { setSeed(null); setRound((r) => r + 1); } }} />
        {!editorOpen && <AskButton gate={gate} busy={sug.busy} name="emotion" label="AI suggest an arc" onClick={() => { setAskedAt(stamp); sug.ask({ for: "emotion" }); }} />}
      </div>
      {sug.error && <div data-ai-error className="text-[12px] text-bad">{sug.error}</div>}
      {sug.result && <ArcSuggestion s={sug.result} editorOpen={editorOpen} busy={sug.busy} sent={sug.sent}
        regenerate={() => { setAskedAt(stamp); sug.regenerate(); }} discard={sug.discard}
        onUse={(arc) => { setSeed(arc); setRound(round + 1); setEditorOpen(true); sug.discard(); }} />}
    </div>
  );
}

function References({ project, body, editable, reload }: { project: string; body: BriefVersion["body"]; editable: boolean; reload: () => void }) {
  const toast = useToast();
  const refs = (body.identity?.references || []) as { id: string; kind: string; text?: string; note?: string }[];
  const [note, setNote] = useState("");
  const [about, setAbout] = useState("");
  const [error, setError] = useState<string | null>(null);
  const send = async (form: FormData) => {
    form.set("project_id", project);
    const r = await fetch("/api/brief/reference", { method: "POST", body: form });
    const j = await r.json();
    setError(r.ok ? null : j.message || j.error);
    if (r.ok) { setNote(""); setAbout(""); }
    reload();
  };
  return (
    <div data-references className="mt-2 space-y-1.5">
      {refs.map((r) => (
        <div key={r.id} className="flex items-center gap-2 text-[12px] text-fg2">
          <span className="rounded border border-line px-1.5 text-[11px] text-fg3">{r.kind}</span>
          <span className="min-w-0 flex-1 truncate">{r.kind === "image" ? "Image kept on this Mac" : r.text}{r.note ? `. Your note: ${r.note}` : ""}</span>
          {editable && <button className={quiet} onClick={async () => { const x = await mb("brief_ref_remove", { project, id: r.id }); if (!x.ok) toast(x); reload(); }}>Remove</button>}
        </div>
      ))}
      {editable && (
        <div className="flex flex-wrap items-center gap-2">
          <input className="min-w-[180px] flex-1" placeholder="A note, or a link (https://…)" value={note} onChange={(e) => setNote(e.target.value)} />
          <input className="min-w-[140px] flex-1" placeholder="Your note about it" value={about} onChange={(e) => setAbout(e.target.value)} />
          <button className={quiet} disabled={!note.trim()} onClick={() => { const f = new FormData();
            f.set(/^https?:\/\//.test(note.trim()) ? "link" : "note", note.trim()); if (about.trim()) f.set("about", about.trim()); send(f); }}>Add reference</button>
          <label className={`${quiet} cursor-pointer`}>Add an image
            <input type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => {
              const file = e.target.files?.[0]; if (!file) return;
              const f = new FormData(); f.set("file", file); if (about.trim()) f.set("about", about.trim()); send(f); e.target.value = ""; }} /></label>
        </div>
      )}
      {error && <div className="text-[12px] text-bad">{error}</div>}
      <div className="text-[11px] text-fg3">An image stays on this Mac. Claude never sees it; only your note about it can be sent.</div>
    </div>
  );
}

export function BriefDocument({ board, version, editable, reload, gate = { ok: false, why: null } }: {
  board: Board; version: BriefVersion; editable: boolean; reload: () => void; gate?: AssistGate;
}) {
  const body = version.body;
  const project = board.project.id;
  const askedBy = new Map(board.turns.filter((t) => t.kind === "skip" || t.kind === "note").flatMap((t) => t.proposals.map((id) => [id, t.text] as const)));
  return (
    <div data-brief-document className="space-y-5">
      {SECTIONS.map((s, i) => {
        const entries = entriesOf(body, s);
        return (
          <section key={s} data-brief-section={s}>
            <h3 className="mb-2 text-[13px] font-medium text-fg">{i + 1}. {TITLES[s]}
              {s === "open_questions" && <span data-open-count className="ml-2 text-fg3">{entries.filter((e) => !e.resolved && e.provenance !== "rejected").length} open</span>}
            </h3>
            {s === "identity" && (
              <div className="text-[12px] text-fg2">
                <div>{body.identity?.title} · {body.identity?.format?.aspect} · song {body.identity?.supplied?.song ? "supplied" : "not supplied"} · lyrics {body.identity?.supplied?.lyrics ? "supplied" : "not supplied"}</div>
                <IdeaEditor key={body.identity?.supplied?.idea || ""} project={project} idea={body.identity?.supplied?.idea || ""}
                  stamp={version.status === "approved" ? undefined : version.updated_at} editable={editable} gate={gate} reload={reload} />
                <References project={project} body={body} editable={editable} reload={reload} />
              </div>
            )}
            {s === "direction" && (
              <div data-direction className="mb-2 text-[12px] text-fg2">
                {body.direction?.concept_id
                  ? <>Selected by you: <b className="text-fg">{board.concepts.find((c) => c.id === body.direction.concept_id)?.title ?? body.direction.concept_id}</b>{body.direction.approach ? ` (${body.direction.approach})` : ""}</>
                  : "No direction selected yet. Selecting is your own step, on the Concepts tab."}
              </div>
            )}
            {s === "emotion" && (
              <div className="mb-2 space-y-2">
                <EmotionStrip board={board} body={body} />
                {body.emotion?.resolution?.type && <div className="text-[12px] text-fg2">Resolution: {words(body.emotion.resolution.type)}</div>}
                {editable && <ArcBlock project={project} body={body} reload={reload} gate={gate} stamp={version.updated_at} />}
              </div>
            )}
            {s !== "identity" && entries.length === 0 && <div className="text-[12px] text-fg3">Nothing yet.</div>}
            <div className="space-y-3">
              {grouped(entries).map((g) => (
                <div key={g.provenance} data-group={g.provenance} className="space-y-1.5">
                  {g.entries.map((e) => <EntryCard key={e.id} entry={e} section={s} project={project} version={version}
                    editable={editable} reload={reload} question={s === "open_questions" ? askedBy.get(e.id) : undefined} />)}
                </div>
              ))}
            </div>
            {editable && ENTRY_SECTIONS.includes(s) && <AddEntry section={s} project={project} reload={reload} gate={gate} stamp={version.updated_at} />}
          </section>
        );
      })}
    </div>
  );
}
