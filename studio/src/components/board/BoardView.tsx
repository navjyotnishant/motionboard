"use client";
// The board: gate bar on top, shot cards in order, the selected shot's panel on the right, film strip and
// waveform below, render queue in a drawer. Chat edits arrive through the event stream and redraw in place.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { getJson, mb, patchShot, useEvents } from "@/lib/client";
import { media } from "@/lib/client";
import { useShortcuts } from "@/lib/shortcuts";
import { TopBar } from "@/components/ui/TopBar";
import { KbdHelp } from "@/components/ui/KbdHelp";
import { useToast } from "@/components/ui/Toast";
import { Animatic } from "@/components/animatic/Animatic";
import { QueuePanel } from "@/components/queue/QueuePanel";
import { SystemLoad } from "@/components/queue/SystemLoad";
import { reviewKind } from "@/components/review/ApproveBar";
import { ShotCard } from "./ShotCard";
import { SidePanel } from "./SidePanel";
import { Timeline } from "./Timeline";
import { FilmStrip } from "./FilmStrip";
import { GateBar } from "./GateBar";
import { ExportMenu } from "./ExportMenu";
import { StoryList } from "./StoryList";
import { ArtDirection } from "@/components/art/ArtDirection";
import { Overview } from "@/components/production/Overview";
import type { Board } from "./types";

type View = "overview" | "grid" | "story" | "art";
const isView = (v: string | null): v is View => v === "overview" || v === "grid" || v === "story" || v === "art";

export function BoardView({ id }: { id: string }) {
  const toast = useToast();
  const [board, setBoard] = useState<Board | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [panel, setPanel] = useState(false);
  const [queueOpen, setQueueOpen] = useState(false);
  const [help, setHelp] = useState(false);
  const [animatic, setAnimatic] = useState(false);
  // Overview is the first tab and the default (Feature 005). A view named in the URL wins, then the view this
  // browser last used, then Overview. `shot` in the URL selects that shot once the board has loaded.
  const [view, setView] = useState<View>("overview");
  const wanted = useRef<number | null>(null);
  useEffect(() => {
    try {
      const q = new URLSearchParams(window.location.search);
      const n = Number(q.get("shot"));
      if (Number.isInteger(n) && n > 0) wanted.current = n;
      const named = q.get("view");
      const saved = localStorage.getItem("mb.view");
      if (isView(named)) setView(named);
      else if (wanted.current) setView("grid");
      else if (isView(saved)) setView(saved);
    } catch {}
  }, []);
  // Choosing a tab is the creator's own choice: remember it, and drop the link's parameters so a reload keeps it.
  const pick = (v: View) => {
    setView(v);
    try { localStorage.setItem("mb.view", v); if (window.location.search) window.history.replaceState(null, "", window.location.pathname); } catch {}
  };
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const stopAt = useRef<number | null>(null);
  const [soloShot, setSoloShot] = useState<string | null>(null);
  const [rejectSignal, setRejectSignal] = useState(0);
  const [tick, setTick] = useState(0);
  const audio = useRef<HTMLAudioElement>(null);

  const load = useCallback(() => {
    getJson<Board>(`/api/projects/${id}`).then((b) => { setBoard(b); setError(null); }).catch((e) => setError(String(e)));
  }, [id]);
  useEffect(load, [load]);
  const [since, setSince] = useState<number | null>(null);
  useEffect(() => { if (board && since === null) setSince(board.seq); }, [board, since]);
  useEvents(since, () => { load(); setTick((t) => t + 1); });

  useEffect(() => {
    let raf = 0;
    const loop = () => {
      const a = audio.current;
      if (a && !a.paused) {
        setTime(a.currentTime);
        if (stopAt.current !== null && a.currentTime >= stopAt.current) { a.pause(); stopAt.current = null; setSoloShot(null); }
      }
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, []);

  const shots = useMemo(() => board?.shots ?? [], [board]);
  useEffect(() => {
    if (!board || wanted.current === null) return;
    const s = board.shots.find((x) => x.ord === wanted.current);
    wanted.current = null; // a shot number that no longer exists selects nothing
    if (s) { setSelected(s.id); setPanel(true); setTime(s.start); if (audio.current) audio.current.currentTime = s.start; }
  }, [board]);
  const sel = shots.find((s) => s.id === selected) || null;
  const playingShot = shots.find((s) => time >= s.start && time < s.end);
  const segment = board ? `${board.project.folder}/audio/segment.wav` : "";

  const seek = (t: number) => { setTime(t); if (audio.current) audio.current.currentTime = t; };
  const move = (d: number) => {
    if (!shots.length) return;
    const i = sel ? shots.indexOf(sel) : -1;
    const n = shots[Math.max(0, Math.min(shots.length - 1, i + d))];
    setSelected(n.id); seek(n.start);
    document.querySelector(`[data-shot="${n.ord}"]`)?.scrollIntoView({ block: "nearest" });
  };
  const toggle = () => {
    const a = audio.current; if (!a) return;
    stopAt.current = null; setSoloShot(null);
    if (a.paused) a.play(); else a.pause();
  };
  // Play one shot's slice of the song (and its clip, in sync) and stop at the cut. A second press stops it.
  const playShot = (id: string) => {
    const a = audio.current; const s = shots.find((q) => q.id === id);
    if (!a || !s) return;
    if (soloShot === id && !a.paused) { a.pause(); stopAt.current = null; setSoloShot(null); return; }
    setSelected(id); setSoloShot(id);
    a.currentTime = s.start; setTime(s.start); stopAt.current = s.end;
    a.play().catch(() => {});
  };

  // A link inside the Overview to another view of this film switches in place; anything else navigates normally.
  const go = (href: string, ev: React.MouseEvent) => {
    const u = new URL(href, window.location.href);
    if (u.pathname !== window.location.pathname || ev.metaKey || ev.ctrlKey || ev.shiftKey) return;
    ev.preventDefault();
    const v = u.searchParams.get("view");
    const n = Number(u.searchParams.get("shot"));
    const s = shots.find((x) => x.ord === n);
    setView(isView(v) ? v : "overview");
    window.history.replaceState(null, "", u.pathname + u.search);
    if (s) { setSelected(s.id); setPanel(true); seek(s.start); }
  };

  useShortcuts(view === "overview" ? {} : {
    space: toggle,
    k: () => audio.current?.pause(),
    j: () => seek(Math.max(0, time - 2)),
    l: () => seek(time + 2),
    left: () => move(-1),
    right: () => move(1),
    e: () => { if (sel) setPanel(true); },
    p: () => { if (sel) playShot(sel.id); },
    q: () => setQueueOpen((o) => !o),
    v: () => setAnimatic(true),
    s: () => pick(view === "grid" ? "story" : "grid"),
    help: () => setHelp((h) => !h),
    escape: () => { setHelp(false); setPanel(false); setAnimatic(false); },
    a: async () => {
      if (!sel || !board) return;
      const kind = reviewKind(board, sel);
      if (!kind) return;
      toast(await mb("review", { project: board.project.id, shot: sel.ord, kind, decision: "approve" }));
      load();
    },
    r: () => { if (sel) { setPanel(true); setRejectSignal((n) => n + 1); } },
  });

  if (error) return <div className="p-6 text-bad">{error}</div>;
  if (!board) return <div className="p-6 text-fg3">Loading…</div>;
  const ratio = board.project.aspect === "16:9";

  return (
    <div className="flex h-full flex-col">
      <audio ref={audio} src={media(segment)} preload="auto" onPlay={() => setPlaying(true)} onEnded={() => setPlaying(false)}
        onPause={() => { setPlaying(false); if (audio.current) setTime(audio.current.currentTime); }} />
      <TopBar title={<span>{board.project.title} <span className="text-fg3">· {board.project.mode ?? "no mode"} · {board.project.visual_look ?? ""}</span></span>}>
        <SystemLoad onOpen={() => setQueueOpen(true)} />
        <GateBar board={board} reload={load} />
        <span className="mx-1 h-5 w-px bg-line" />
        <span className="flex overflow-hidden rounded border border-line text-[12px]">
          {(["overview", "grid", "story", "art"] as const).map((v) => (
            <button key={v} data-view={v} onClick={() => pick(v)} className={`px-2 py-1 ${view === v ? "bg-s3 text-fg" : "text-fg3 hover:bg-s2"}`}>
              {v === "overview" ? "Overview" : v === "grid" ? "Grid" : v === "story" ? "Story" : "Art"}
            </button>
          ))}
        </span>
        <button className="rounded px-2 py-1 text-[12px] text-fg2 hover:bg-s3" onClick={() => setAnimatic(true)}>Animatic <kbd className="opacity-50">V</kbd></button>
        <button className="rounded px-2 py-1 text-[12px] text-fg2 hover:bg-s3" onClick={() => setQueueOpen((o) => !o)}>Queue <kbd className="opacity-50">Q</kbd></button>
        {board.brief?.led && <Link data-brief-link href={`/p/${board.project.id}/brief`} className="rounded px-2 py-1 text-[12px] text-fg2 hover:bg-s3">Brief</Link>}
        <ExportMenu board={board} />
        <button className="rounded px-2 py-1 text-[12px] text-fg3 hover:bg-s3" onClick={() => setHelp(true)}>?</button>
      </TopBar>
      <div className="flex min-h-0 flex-1">
        <main className="scroll-thin min-w-0 flex-1 overflow-y-auto p-4">
          {view !== "art" && view !== "overview" && shots.length === 0 && (
            <div className="rounded-md border border-dashed border-line p-10 text-center text-fg2">
              No shots yet. Draft the board from chat or the start page.
            </div>
          )}
          {view === "overview" ? (
            <Overview board={board} onGo={go} />
          ) : view === "art" ? (
            <ArtDirection board={board} reload={load} onOpenShot={(ord) => {
              const q = shots.find((x) => x.ord === ord);
              if (q) { pick("grid"); setSelected(q.id); setPanel(true); seek(q.start); }
            }} />
          ) : view === "story" ? (
            <StoryList board={board} selected={selected} playing={playingShot?.id ?? null}
              solo={playing ? soloShot : null} onPlay={playShot}
              onSelect={(sid) => { setSelected(sid); const q = shots.find((x) => x.id === sid); if (q) seek(q.start); }}
              onOpen={(sid) => { setSelected(sid); setPanel(true); }} />
          ) : (
          <div className={`grid gap-3 ${ratio ? "grid-cols-[repeat(auto-fill,minmax(260px,1fr))]" : "grid-cols-[repeat(auto-fill,minmax(190px,1fr))]"}`}>
            {shots.map((s) => (
              <ShotCard key={s.id} board={board} shot={s} selected={s.id === selected} playing={s.id === playingShot?.id}
                audioOn={playing} offset={s.id === playingShot?.id ? time - s.start : 0}
                solo={soloShot === s.id && playing} onPlay={() => playShot(s.id)}
                onSelect={() => { setSelected(s.id); seek(s.start); }} onOpen={() => { setSelected(s.id); setPanel(true); }} />
            ))}
          </div>
          )}
        </main>
        {panel && sel && view !== "overview" && (
          <SidePanel board={board} shot={sel} onClose={() => setPanel(false)} reload={load} rejectSignal={rejectSignal} />
        )}
      </div>
      {view !== "overview" && <FilmStrip board={board} selected={selected} onSelect={(sid) => { setSelected(sid); const s = shots.find((q) => q.id === sid); if (s) seek(s.start); }} />}
      {view !== "overview" && <Timeline board={board} time={time} playing={playing} onToggle={toggle} selected={selected} onSeek={seek} onSelect={setSelected}
        onMoveCut={async (ord, end) => {
          const s = shots.find((q) => q.ord === ord)!;
          const r = await patchShot(s.id, s.updated_at, { end });
          if (r.status !== 200) toast("ok" in r.body ? r.body : { ok: false, command: "move", data: {}, verified: [], not_verified: [], next: null,
            error: { code: "MOVE", message: r.body.message || r.body.error || "move failed" } });
          load();
        }} />}
      {queueOpen && <QueuePanel onClose={() => setQueueOpen(false)} tick={tick} />}
      {help && <KbdHelp onClose={() => setHelp(false)} />}
      {animatic && <Animatic board={board} audio={media(segment)} onClose={() => setAnimatic(false)} />}
    </div>
  );
}
