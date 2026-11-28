"use client";
// Production Dashboard: one card per film with its artwork, status, stage line, what needs the creator and the
// next action. Everything shown is the production read model from /api/projects (lib/production.ts); this file
// filters, sorts and draws. Changes from chat or the worker arrive through the event stream.
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { getJson, media, useEvents } from "@/lib/client";
import { ago, mss, STATUS_LABEL, type Production, type Status } from "@/lib/production";
import { SeverityMark, StageLine, StatusBadge } from "./parts";
import { MediaImage } from "@/components/ui/Media";
import { StorageNotice } from "@/components/settings/Storage";

const FILTERS: ("all" | Status)[] = ["all", "in_production", "needs_review", "blocked", "completed"];
const LIVE = new Set(["project", "shot", "asset_version", "render_job", "stage_approval", "art_direction", "critique", "plate_request",
  "delivery", "creative_brief"]);

export function ProjectCard({ p }: { p: Production }) {
  const worst = p.attention.find((a) => a.severity !== "info");
  const meta = [p.aspect, mss(p.length_s), p.mode].filter(Boolean).join(" · ");
  return (
    <article data-production={p.id} aria-labelledby={`t-${p.id}`}
      className="flex flex-col overflow-hidden rounded-md border border-line bg-s1 focus-within:border-line-strong hover:border-line-strong">
      <div className="relative aspect-video bg-s2">
        {p.artwork
          ? <MediaImage src={media(p.artwork, p.updated_at)} alt="" className="absolute inset-0 h-full w-full object-cover" loading="lazy" />
          : <div data-no-artwork className="flex h-full items-center justify-center px-4 text-center text-[13px] text-fg3">No artwork yet</div>}
        <div className="absolute right-2 top-2"><StatusBadge status={p.status} /></div>
        <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 to-transparent px-3 pb-2 pt-8">
          <h2 id={`t-${p.id}`} className="truncate text-[16px] font-medium text-white">{p.title}</h2>
          <div className="text-[12px] text-white/70">{meta}</div>
        </div>
      </div>
      <div className="flex flex-1 flex-col gap-3 p-3">
        <StageLine stages={p.stages} compact />
        {/* attention on one line, the next action on its own line, so neither is cut on a narrow card */}
        <div className="flex min-h-[44px] flex-col items-start gap-1.5 text-[12px]">
          {p.status === "completed" ? (
            <span className="text-fg2" title={p.completed_at ?? ""}>{p.statusLine} · {ago(p.completed_at)}</span>
          ) : (
            <>
              {p.count > 0 && worst && (
                <span data-attention-count={p.count} className="inline-flex max-w-full items-start gap-1.5 rounded border border-line px-1.5 py-0.5 text-fg">
                  <span className="mt-px"><SeverityMark severity={worst.severity} /></span>
                  <span>{p.count === 1 ? worst.title : `${p.count} items need attention`}</span>
                </span>
              )}
              {p.count === 0 && <span className="text-fg3">{p.statusLine}</span>}
              {p.next && <span data-next className="text-fg2">Next: {p.next.label}</span>}
            </>
          )}
        </div>
        <Link href={p.resume.href} data-resume
          className={`mt-auto rounded px-3 py-1.5 text-center text-[13px] font-medium ${p.status === "completed"
            ? "border border-line text-fg hover:bg-s3" : "bg-accent text-accent-ink"}`}>
          {p.resume.label}
        </Link>
      </div>
    </article>
  );
}

export function ProductionHome() {
  const [projects, setProjects] = useState<Production[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | Status>("all");
  const [sort, setSort] = useState<"recent" | "title">("recent");
  const load = useCallback(() => {
    getJson<{ projects: Production[] }>("/api/projects").then((d) => { setProjects(d.projects); setError(null); }).catch((e) => setError(String(e)));
  }, []);
  useEffect(load, [load]);
  // one reload a second at most, however many events arrive
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEvents(projects ? 0 : null, (ev) => {
    if (!ev.some((e) => LIVE.has(e.entity)) || timer.current) return;
    timer.current = setTimeout(() => { timer.current = null; load(); }, 1000);
  });
  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);

  const counts = useMemo(() => {
    const c: Record<string, number> = { all: projects?.length ?? 0 };
    for (const p of projects ?? []) c[p.status] = (c[p.status] ?? 0) + 1;
    return c;
  }, [projects]);
  const shown = useMemo(() => {
    const list = (projects ?? []).filter((p) => filter === "all" || p.status === filter);
    return sort === "title" ? [...list].sort((a, b) => a.title.localeCompare(b.title)) : list; // the route returns newest first
  }, [projects, filter, sort]);

  return (
    <div className="mx-auto max-w-[1500px]">
      <div className="mb-5 flex flex-wrap items-end gap-3">
        <div className="min-w-0">
          <h1 className="text-[22px] font-medium">Production Dashboard</h1>
          <p className="text-[13px] text-fg2">Your films, their progress and what needs your attention.</p>
        </div>
        <Link href="/new" className="ml-auto rounded bg-accent px-3 py-1.5 text-[13px] font-medium text-accent-ink">New Project</Link>
      </div>
      <StorageNotice />

      {error && (
        <div data-home-error role="alert" className="rounded-md border border-line bg-s1 p-6 text-bad">
          {error} <button className="ml-2 rounded border border-line px-2 py-0.5 text-[12px] text-fg2" onClick={load}>Try again</button>
        </div>
      )}
      {!error && !projects && (
        <div data-home-loading className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,300px),1fr))] gap-4" aria-busy="true">
          {[0, 1, 2].map((i) => <div key={i} className="h-[340px] animate-pulse rounded-md border border-line bg-s1" />)}
        </div>
      )}
      {!error && projects && projects.length === 0 && (
        <div data-home-empty className="rounded-md border border-dashed border-line p-10 text-center text-fg2">
          No projects yet. Start one here or ask Claude to make a music video.
        </div>
      )}
      {!error && projects && projects.length > 0 && (
        <>
          <div className="mb-4 flex flex-wrap items-center gap-2">
            <div role="group" aria-label="Filter projects by status" className="flex flex-wrap gap-2">
              {FILTERS.map((f) => (
                <button key={f} data-filter={f} aria-pressed={filter === f} onClick={() => setFilter(f)}
                  className={`rounded border px-2.5 py-1 text-[12px] ${filter === f ? "border-line-strong bg-s3 text-fg" : "border-line text-fg2 hover:text-fg"}`}>
                  {f === "all" ? "All Projects" : STATUS_LABEL[f]} <span className="ml-1 text-fg3">{counts[f] ?? 0}</span>
                </button>
              ))}
            </div>
            <label className="ml-auto flex items-center gap-2 text-[12px] text-fg3">Sort
              <select data-sort value={sort} onChange={(e) => setSort(e.target.value as "recent" | "title")} className="w-auto py-0.5 text-[12px]">
                <option value="recent">Recent activity</option>
                <option value="title">Title</option>
              </select>
            </label>
          </div>
          {shown.length === 0
            ? <div data-filter-empty className="rounded-md border border-dashed border-line p-8 text-center text-fg2">No projects with this status.</div>
            : (
              <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,300px),1fr))] gap-4">
                {shown.map((p) => <ProjectCard key={p.id} p={p} />)}
              </div>
            )}
        </>
      )}
    </div>
  );
}
