"use client";
// Start a project: title and song first, the rest under "More". Then three ways on: a Creative Brief (first,
// and optional), a Template (mode plus look), or Quick Start (three concepts with Claude). Template and Quick
// Start end with `mb draft` and open the board, as they always did, and create no brief.
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { getJson, mb } from "@/lib/client";
import { useToast } from "@/components/ui/Toast";
import { TemplatePicker, type Mode, type Look } from "./TemplatePicker";
import { BrainstormForm, type Concept } from "./BrainstormForm";

export function StartFlow() {
  const toast = useToast();
  const router = useRouter();
  const [step, setStep] = useState<"song" | "choose">("song");
  const [busy, setBusy] = useState<string | null>(null);
  const [project, setProject] = useState<string | null>(null);
  const [modes, setModes] = useState<{ modes: Mode[]; looks: Look[] } | null>(null);
  const [path, setPath] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // A drafting failure is shown beside the control that was used (Template or Quick Start), and scrolled to.
  const [failed, setFailed] = useState<{ at: "template" | "quick"; text: string } | null>(null);
  const failedRef = useRef<HTMLDivElement>(null);
  useEffect(() => { if (failed) failedRef.current?.scrollIntoView({ block: "nearest" }); }, [failed]);
  useEffect(() => { getJson<{ modes: Mode[]; looks: Look[] }>("/api/modes").then(setModes).catch(() => {}); }, []);

  async function create(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy("create"); setError(null);
    const r = await fetch("/api/start", { method: "POST", body: new FormData(e.currentTarget) });
    const j = await r.json();
    setBusy(null);
    if (!r.ok) { setError(j.error || j.created?.error?.message || "could not create the project"); return; }
    if (j.analyzed) toast(j.analyzed);
    setProject(j.project); setStep("choose");
  }

  // A Quick Start concept is selected first; if selecting it fails, nothing is drafted and the reason is shown.
  async function draft(mode: string, look: string, shotsFile?: string, concept?: string) {
    if (!project) return;
    const at = concept ? "quick" : "template";
    setBusy("draft"); setFailed(null);
    if (concept) {
      const chosen = await mb("concepts_choose", { project, concept });
      if (!chosen.ok) {
        setBusy(null);
        setFailed({ at, text: `The concept could not be selected, so no board was drafted: ${chosen.error?.message || "the engine refused"}` });
        return;
      }
    }
    const r = await mb("draft", { project, mode, look, shots_file: shotsFile });
    setBusy(null); toast(r);
    if (r.ok) router.push(`/p/${project}?view=grid`);
    else setFailed({ at, text: `The board was not drafted: ${r.error?.message || "the engine refused"}` });
  }

  async function startBrief() {
    if (!project) return;
    setBusy("brief");
    const r = await mb("brief_start", { project });
    setBusy(null);
    if (!r.ok) { toast(r); return; }
    router.push(`/p/${project}/brief`);
  }

  if (step === "song") {
    return (
      <form onSubmit={create} className="mx-auto max-w-[640px] space-y-4">
        <h1 className="text-[20px] font-medium">New project</h1>
        <label className="block"><span className="mb-1 block text-[12px] text-fg3">Title</span>
          <input name="title" required placeholder="Paper Boats" /></label>
        <div>
          <span className="mb-1 block text-[12px] text-fg3">Song</span>
          {path
            ? <input name="song_path" placeholder="/Users/you/Music/song.wav" />
            : <input type="file" name="song_file" accept="audio/*" className="py-2" />}
          <button type="button" className="mt-1 text-[12px] text-fg3 hover:text-fg2" onClick={() => setPath(!path)}>
            {path ? "Choose a file instead" : "Give a path on this Mac instead"}
          </button>
        </div>
        <details data-more className="rounded border border-line p-3">
          <summary className="cursor-pointer text-[13px] text-fg2">More: lyrics, idea, aspect, people</summary>
          <div className="mt-3 space-y-4">
            <label className="block"><span className="mb-1 block text-[12px] text-fg3">Lyrics (optional, improves line timing)</span>
              <textarea name="lyrics" rows={6} /></label>
            <label className="block"><span className="mb-1 block text-[12px] text-fg3">Idea (optional)</span>
              <textarea name="idea" rows={2} placeholder="Two strangers fold paper boats on a night river" /></label>
            <div className="flex gap-4">
              <label className="block flex-1"><span className="mb-1 block text-[12px] text-fg3">Aspect</span>
                <select name="aspect" defaultValue="9:16"><option value="9:16">9:16 vertical</option><option value="16:9">16:9 wide</option></select></label>
              <label className="block flex-1"><span className="mb-1 block text-[12px] text-fg3">People</span>
                <select name="look" defaultValue="stylized"><option value="stylized">Stylized</option>
                  <option value="realistic">Realistic (flagged as synthetic)</option></select></label>
            </div>
          </div>
        </details>
        {error && <div className="text-bad">{error}</div>}
        <button disabled={!!busy} className="rounded bg-accent px-4 py-2 font-medium text-accent-ink">
          {busy ? "Creating and analysing the song…" : "Create and analyse"}
        </button>
      </form>
    );
  }

  return (
    <div className="mx-auto max-w-[1100px] space-y-8">
      <div>
        <h1 className="text-[20px] font-medium">How do you want to start?</h1>
        <p className="text-fg2">Develop the idea in a creative brief first, or go straight to a board with a template or Quick Start.</p>
      </div>
      <section data-start="brief" className="rounded-md border border-line bg-s1 p-4">
        <h2 className="text-[15px] font-medium">Creative Brief</h2>
        <p className="mt-1 text-[13px] text-fg2">
          Work out what the film is for, who it is for and what it must feel like, then explore directions. You can
          write it yourself or talk it through with Claude. It is optional: the two ways below skip it.
        </p>
        <button disabled={!!busy} onClick={startBrief} className="mt-3 rounded bg-accent px-4 py-1.5 font-medium text-accent-ink">
          {busy === "brief" ? "Opening…" : "Start with a creative brief"}
        </button>
      </section>
      <section data-start="template">
        <h2 className="mb-3 text-[15px] font-medium">Template</h2>
        {modes ? <TemplatePicker modes={modes.modes} looks={modes.looks} busy={busy === "draft"}
          onPick={(m, l) => draft(m, l)} /> : <div className="text-fg3">Loading modes…</div>}
        {failed?.at === "template" && <div ref={failedRef} data-start-error role="alert" className="mt-3 text-bad">{failed.text}</div>}
      </section>
      <section data-start="quick">
        <h2 className="mb-1 text-[15px] font-medium">Quick Start</h2>
        <p className="mb-3 text-[13px] text-fg2">Three concepts with shot lists from Claude. Pick one to draft the board.</p>
        {project && <BrainstormForm project={project} looks={modes?.looks ?? []} busy={busy === "draft"}
          onPick={(c: Concept) => draft(c.mode, c.look, c.shots_file, c.id)} />}
        {failed?.at === "quick" && <div ref={failedRef} data-start-error role="alert" className="mt-3 text-bad">{failed.text}</div>}
      </section>
    </div>
  );
}
