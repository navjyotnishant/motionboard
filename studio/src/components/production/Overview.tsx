"use client";
// Project Overview: the film's front page. Six sections, each a view of state the engine already holds. Nothing
// is edited or approved here: every stage and attention item links into the existing Grid, Story or Art view, and
// approvals stay on the gate bar. The Art Direction section reuses Feature 003's helpers.
import Link from "next/link";
import { media } from "@/lib/client";
import { palette, statusOf } from "@/lib/art";
import { ago, mss } from "@/lib/production";
import type { Board } from "@/components/board/types";
import { AttentionList, StageLine, StatusBadge } from "./parts";
import { MediaImage } from "@/components/ui/Media";

type Go = (href: string, ev: React.MouseEvent) => void;

function Section({ name, title, aside, children }: { name: string; title: string; aside?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section data-section={name} aria-labelledby={`s-${name}`} className="rounded-md border border-line bg-s1 p-4">
      <div className="mb-3 flex items-center gap-2">
        <h2 id={`s-${name}`} className="text-[14px] font-medium">{title}</h2>
        <span className="ml-auto text-[12px] text-fg3">{aside}</span>
      </div>
      {children}
    </section>
  );
}

function Foundation({ board }: { board: Board }) {
  const b = board.overview.brief;
  const pid = board.project.id;
  if (!b.available) {
    return <p data-brief-state="unavailable" className="text-[13px] text-fg3">Creative brief: not available in this version of Motionboard.</p>;
  }
  if (b.status === "none") {
    return (
      <p data-brief-state="none" className="text-[13px] text-fg2">No creative brief yet.{" "}
        <Link className="text-fg underline" href={`/p/${pid}/brief`}>Open the brief workspace</Link></p>
    );
  }
  const label = b.status === "approved" ? `Approved v${b.version}` : b.status === "in_review" ? `Awaiting your review v${b.version}` : `Draft v${b.version}`;
  const part = (title: string, list: string[]) => list.length > 0 && (
    <div><dt className="text-[11px] text-fg3">{title}</dt><dd className="text-[13px] text-fg2">{list.join(" · ")}</dd></div>
  );
  const any = b.intention.length + b.experience.length + b.emotion.length > 0;
  return (
    <div data-brief-state={b.status}>
      <div className="mb-2 flex items-center gap-2 text-[13px]">
        <Link className="text-fg underline" href={`/p/${pid}/brief`}>Creative brief</Link>
        <span className="rounded-full border border-line px-2 py-0.5 text-[11px] text-fg2">{label}</span>
        {b.revision && <span className="text-[11px] text-fg3">revision v{b.revision} in progress</span>}
      </div>
      {any ? (
        <dl className="space-y-2">
          {part("Intention", b.intention)}
          {part("Audience experience", b.experience)}
          {part("Emotional journey", b.emotion)}
        </dl>
      ) : <p className="text-[12px] text-fg3">Nothing in this brief is confirmed by you yet, so nothing is shown here.</p>}
    </div>
  );
}

export function Overview({ board, onGo }: { board: Board; onGo: Go }) {
  const { production: p, activity, idea, concept } = board.overview;
  const art = statusOf(board.artDirection);
  const body = (board.artDirection.pending?.status === "in_review" ? board.artDirection.pending : board.artDirection.approved ?? board.artDirection.pending)?.body;
  const swatches = palette(body);
  const artHref = `/p/${p.id}?view=art`;
  const approvedAt = board.artDirection.approved?.approved_at ?? null;
  const worked = p.attention.filter((a) => a.severity !== "info");
  const meta = [p.aspect, mss(p.length_s), p.mode, p.look].filter(Boolean).join(" · ");
  const tone = { idle: "var(--text-3)", warn: "var(--warn)", ok: "var(--ok)", info: "var(--info)" }[art.tone];

  return (
    <div data-view-body="overview" className="mx-auto grid max-w-[1400px] gap-4 lg:grid-cols-[minmax(0,320px)_minmax(0,1fr)]">
      <Section name="identity" title="Film Identity" aside={<StatusBadge status={p.status} />}>
        <div className="relative overflow-hidden rounded border border-line bg-s2" style={{ aspectRatio: "16 / 9" }}>
          {p.artwork
            ? <MediaImage src={media(p.artwork, p.updated_at)} alt="" className="absolute inset-0 h-full w-full object-cover" />
            : <div data-no-artwork className="flex h-full items-center justify-center text-[13px] text-fg3">No artwork yet</div>}
        </div>
        <div className="mt-3 text-[16px] font-medium">{p.title}</div>
        <div className="text-[12px] text-fg3">{meta}</div>
        <p className="mt-2 text-[13px] text-fg2">{p.statusLine}</p>
        {(concept || idea) && (
          <dl className="mt-3 space-y-2">
            {concept && <div><dt className="text-[11px] text-fg3">Concept</dt><dd className="text-[13px] text-fg2">{concept.title}{concept.premise ? `. ${concept.premise}` : ""}</dd></div>}
            {idea && <div><dt className="text-[11px] text-fg3">Idea</dt><dd className="text-[13px] text-fg2">{idea}</dd></div>}
          </dl>
        )}
      </Section>

      <div className="grid min-w-0 content-start gap-4 xl:grid-cols-2">
        <div className="xl:col-span-2">
          <Section name="pipeline" title="Production Pipeline" aside="Each stage opens its workflow. Approving stays on the gate bar above.">
            <StageLine stages={p.stages} onGo={onGo} />
          </Section>
        </div>

        <Section name="attention" title="Attention Required"
          aside={worked.length ? <span data-attention-count={worked.length}>{worked.length} {worked.length === 1 ? "item" : "items"}</span> : null}>
          <AttentionList items={p.attention} onGo={onGo} />
        </Section>

        <Section name="foundation" title="Creative Foundation"><Foundation board={board} /></Section>

        <Section name="art" title="Art Direction">
          <Link href={artHref} onClick={(e) => onGo(artHref, e)} className="block rounded border border-line bg-s2 p-2.5 hover:border-line-strong">
            <div className="flex items-center gap-2 text-[13px]">
              <span data-art-status style={{ color: tone }}>{art.label}</span>
              {approvedAt && <span className="text-[11px] text-fg3" title={approvedAt}>approved {ago(approvedAt)}</span>}
              <span className="ml-auto text-[12px] text-fg2">Open <span aria-hidden>›</span></span>
            </div>
            {board.artDirection.required && <div className="mt-1 text-[12px] text-warn">Plates wait for this direction to be approved.</div>}
            {swatches.length > 0 && (
              <ul data-palette className="mt-2 flex flex-wrap gap-1.5" aria-label="Palette">
                {swatches.slice(0, 8).map((s) => (
                  <li key={s.hex + s.name} title={`${s.name} ${s.hex}${s.role ? `, ${s.role}` : ""}`} className="flex items-center gap-1 text-[11px] text-fg3">
                    <span className="h-5 w-5 rounded border border-line" style={{ background: s.hex }} />{s.name || s.hex}
                  </li>
                ))}
              </ul>
            )}
            {art.version === null && <div className="mt-1 text-[12px] text-fg3">This film has no Art Direction Bible. It is optional.</div>}
          </Link>
        </Section>

        <Section name="activity" title="Recent Activity">
          {activity.length === 0 ? <p className="text-[12px] text-fg3">No recorded activity yet.</p> : (
            <ol className="space-y-1.5">
              {activity.map((a, i) => (
                <li key={i} className="flex items-baseline gap-2 text-[13px]">
                  {a.href
                    ? <Link href={a.href} onClick={(e) => onGo(a.href!, e)} className="min-w-0 flex-1 truncate text-fg2 hover:text-fg">{a.text}</Link>
                    : <span className="min-w-0 flex-1 truncate text-fg2">{a.text}</span>}
                  <time dateTime={a.at} title={a.at} className="shrink-0 text-[11px] text-fg3">{ago(a.at)}</time>
                </li>
              ))}
            </ol>
          )}
        </Section>
      </div>
    </div>
  );
}
