"use client";
// Shared pieces of the Production Dashboard: the status badge, the stage line and the attention list. They only
// render what lib/production.ts computed; no status is worked out here. Severity and state are always said in
// words and shape as well as colour.
import Link from "next/link";
import { STAGE_LABEL, STATE_WORDS, STATUS_LABEL, type AttentionItem, type Severity, type Stage, type StageState, type Status } from "@/lib/production";

const STATUS_TONE: Record<Status, string> = { not_started: "var(--idle)", in_production: "var(--info)", needs_review: "var(--warn)",
  blocked: "var(--bad)", completed: "var(--ok)" };
const STATE_TONE: Record<StageState, string> = { not_started: "var(--idle)", in_progress: "var(--accent)", waiting: "var(--warn)",
  blocked: "var(--bad)", complete: "var(--ok)", not_used: "var(--idle)", unavailable: "var(--idle)" };
const SEV_TONE: Record<Severity, string> = { error: "var(--bad)", warning: "var(--warn)", info: "var(--info)" };
const SEV_WORD: Record<Severity, string> = { error: "Error", warning: "Needs you", info: "Info" };

export function StatusBadge({ status }: { status: Status }) {
  return (
    <span data-status={status} className="inline-flex items-center gap-1.5 rounded-full border border-line bg-bg/80 px-2 py-0.5 text-[11px] text-fg">
      <span aria-hidden className="h-1.5 w-1.5 rounded-full" style={{ background: STATUS_TONE[status] }} />
      {STATUS_LABEL[status]}
    </span>
  );
}

/** A shape per severity, so it reads without colour: a cross for errors, a triangle mark for warnings, a dot for information. */
export function SeverityMark({ severity }: { severity: Severity }) {
  return (
    <span aria-hidden className="inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[10px] font-bold leading-none"
      style={{ color: SEV_TONE[severity], border: `1px solid ${SEV_TONE[severity]}` }}>
      {severity === "error" ? "×" : severity === "warning" ? "!" : "i"}
    </span>
  );
}

function Dot({ state }: { state: StageState }) {
  const tone = STATE_TONE[state];
  const hollow = state === "not_started" || state === "not_used" || state === "unavailable";
  return (
    <span aria-hidden className="flex h-3.5 w-3.5 items-center justify-center rounded-full text-[9px] font-bold leading-none"
      style={{ background: hollow ? "transparent" : tone, border: `1.5px ${state === "not_used" || state === "unavailable" ? "dashed" : "solid"} ${tone}`,
        color: "var(--bg)" }}>
      {state === "complete" ? "✓" : state === "blocked" ? "×" : state === "waiting" ? "!" : ""}
    </span>
  );
}

/**
 * The six stages. `compact` (cards) shows dots and short labels with the full wording for screen readers and on
 * hover; the full form (Overview) makes each stage a link to its existing workflow, with its reason.
 */
export function StageLine({ stages, compact, onGo }: { stages: Stage[]; compact?: boolean; onGo?: (href: string, ev: React.MouseEvent) => void }) {
  if (compact) {
    return (
      <ol data-stage-line className="flex items-start">
        {stages.map((s, i) => (
          <li key={s.name} data-stage={s.name} data-state={s.state} title={`${STAGE_LABEL[s.name]}: ${STATE_WORDS[s.state]}. ${s.reason}`}
            className="flex min-w-0 flex-1 flex-col items-center gap-1">
            <span className="flex w-full items-center">
              <span className="h-px flex-1" style={{ background: i ? "var(--line)" : "transparent" }} />
              <Dot state={s.state} />
              <span className="h-px flex-1" style={{ background: i < stages.length - 1 ? "var(--line)" : "transparent" }} />
            </span>
            <span className="truncate text-[10px] text-fg3" aria-hidden>{STAGE_LABEL[s.name]}</span>
            <span className="sr-only">{STAGE_LABEL[s.name]}: {STATE_WORDS[s.state]}</span>
          </li>
        ))}
      </ol>
    );
  }
  return (
    <ol data-stage-line className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
      {stages.map((s) => (
        <li key={s.name}>
          <Link href={s.href} onClick={(e) => onGo?.(s.href, e)} data-stage={s.name} data-state={s.state}
            className="flex h-full flex-col gap-1 rounded border border-line bg-s2 p-2.5 hover:border-line-strong">
            <span className="flex items-center gap-2 text-[13px] font-medium"><Dot state={s.state} />{STAGE_LABEL[s.name]}</span>
            <span className="text-[11px] capitalize" style={{ color: STATE_TONE[s.state] === "var(--idle)" ? "var(--text-3)" : STATE_TONE[s.state] }}>
              {STATE_WORDS[s.state]}</span>
            <span className="text-[11px] text-fg3">{s.reason}</span>
          </Link>
        </li>
      ))}
    </ol>
  );
}

/** Every item navigates and does nothing else: approving and discarding stay in their own workflows. */
export function AttentionList({ items, onGo }: { items: AttentionItem[]; onGo?: (href: string, ev: React.MouseEvent) => void }) {
  if (!items.length) return <p data-attention-empty className="text-[12px] text-fg3">Nothing needs you right now.</p>;
  return (
    <ul className="space-y-1.5">
      {items.map((a, i) => (
        <li key={`${a.kind}-${i}`}>
          <Link href={a.href} onClick={(e) => onGo?.(a.href, e)} data-attention={a.kind} data-severity={a.severity}
            className="flex items-start gap-2.5 rounded border border-line bg-s2 p-2.5 hover:border-line-strong">
            <span className="mt-0.5"><SeverityMark severity={a.severity} /></span>
            <span className="min-w-0 flex-1">
              <span className="block text-[13px] text-fg">{a.title}</span>
              <span className="block text-[11px] text-fg3">
                <span style={{ color: SEV_TONE[a.severity] }}>{SEV_WORD[a.severity]}</span> · {STAGE_LABEL[a.stage]}
                {a.shots.length ? ` · shot${a.shots.length === 1 ? "" : "s"} ${a.shots.slice(0, 6).join(", ")}${a.shots.length > 6 ? "…" : ""}` : ""}
              </span>
              <span className="mt-0.5 block text-[12px] text-fg2">{a.reason}</span>
            </span>
            <span className="shrink-0 self-center text-[12px] text-fg2">{a.action} <span aria-hidden>›</span></span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
