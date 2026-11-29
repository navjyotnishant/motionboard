"use client";
// Storage: where project files live, moving them into Google Drive, and freeing the space a released film takes on
// this Mac. Every step is the engine's (mb storage, mb release); each shows its plan before anything changes, and
// nothing here deletes a file.
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { mb, type Report } from "@/lib/client";

type Where = { kind: "my_drive" | "drive_backup" | "cloud" | "local"; label: string; account?: string };
type Item = { id: string; title: string; folder: string; where: Where["kind"]; released: boolean; exists: boolean;
  files: number; bytes: number; local_bytes: number; online_only: number };
export type StorageStatus = { projects_root: string; set_by: "env" | "settings" | "default"; where: Where; protected: boolean;
  drive: { account: string; my_drive: string }[]; suggest: { to: string; account: string; why: string } | null;
  settings_file: string; projects: Item[] };
type Plan = { to: string; bytes: number; projects: { id: string; title: string; action: string; why?: string }[] };

const quiet = "rounded border border-line px-3 py-1 text-[12px] text-fg2 hover:text-fg disabled:opacity-50";
const primary = "rounded bg-accent px-3 py-1 text-[12px] font-medium text-accent-ink disabled:opacity-50";
export const size = (n: number) => (n >= 1e9 ? `${(n / 1e9).toFixed(1)} GB` : n >= 1e6 ? `${Math.round(n / 1e6)} MB`
  : n > 0 ? `${Math.max(1, Math.round(n / 1e3))} KB` : "0");
const TONE: Record<Where["kind"], string> = { my_drive: "var(--ok)", drive_backup: "var(--ok)", cloud: "var(--ok)", local: "var(--warn)" };

export function StorageSettings() {
  const [s, setS] = useState<StorageStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const [freeing, setFreeing] = useState<{ id: string; bytes: number } | null>(null);

  const load = useCallback(async () => {
    const r = await mb("storage_status", {});
    if (r.ok) { setS(r.data as StorageStatus); setError(null); } else setError(r.error?.message || "could not read storage");
  }, []);
  useEffect(() => { load(); }, [load]);

  const failed = (r: Report) => { setError(`${r.error?.message || "it did not work"}${r.error?.hint ? `. ${r.error.hint}` : ""}`); };
  async function proposeMove() {
    setBusy("plan"); setError(null); setDone(null);
    const r = await mb("storage_move", {});
    setBusy(null);
    if (r.ok) setPlan(r.data as Plan); else failed(r);
  }
  async function move() {
    if (!plan) return;
    setBusy("move"); setError(null);
    const r = await mb("storage_move", { to: plan.to, confirm: true });
    setBusy(null);
    if (!r.ok) { failed(r); return; }
    setPlan(null);
    const d = r.data as { moved: number; left_behind: string[] };
    setDone(`Moved ${d.moved} project folder${d.moved === 1 ? "" : "s"}. Google Drive is uploading them now. The old folders were `
      + `left where they were; remove them yourself once Drive shows the upload is done. Restart the Studio (mb studio stop, then mb studio) so it uses the new folder.`);
    load();
  }
  async function proposeFree(id: string) {
    setBusy(`free-${id}`); setError(null); setDone(null);
    const r = await mb("release", { project: id });
    setBusy(null);
    if (r.ok) setFreeing({ id, bytes: Number((r.data as { would_free_bytes: number }).would_free_bytes) }); else failed(r);
  }
  async function free(id: string) {
    setBusy(`free-${id}`); setError(null);
    const r = await mb("release", { project: id, confirm: true });
    setBusy(null); setFreeing(null);
    if (!r.ok) { failed(r); return; }
    const d = r.data as { freed_bytes: number; still_local_count: number };
    setDone(`Freed ${size(d.freed_bytes)} on this Mac. Every file is still in Google Drive and downloads again when opened.`
      + (d.still_local_count ? ` ${d.still_local_count} files are still uploading and stayed on this Mac; free up space again later.` : ""));
    load();
  }

  return (
    <section id="storage" data-storage className="rounded-md border border-line bg-s1 p-5">
      <h2 className="mb-1 text-[15px] font-medium">Storage</h2>
      <p className="mb-3 text-[12px] text-fg3">Where your project files live. In Google Drive they are kept in the cloud, and a released film can give its space on this Mac back.</p>
      {!s && !error && <div className="text-[12px] text-fg3">Checking…</div>}
      {s && (
        <>
          <dl className="grid grid-cols-[120px_1fr] gap-y-1 text-[12px]">
            <dt className="text-fg3">Projects folder</dt><dd data-projects-root className="break-all font-mono text-fg2">{s.projects_root}</dd>
            <dt className="text-fg3">Kept by</dt>
            <dd><span data-storage-where={s.where.kind} style={{ color: TONE[s.where.kind] }}>{s.where.label}</span>
              {s.set_by === "env" && <span className="ml-2 text-fg3">(set by MB_PROJECTS)</span>}</dd>
            <dt className="text-fg3">Google Drive</dt>
            <dd data-drive className="text-fg2">{s.drive.length ? s.drive.map((d) => d.account).join(", ") : "not set up on this Mac"}</dd>
          </dl>
          {s.suggest && !plan && (
            <div data-storage-suggest className="mt-3 rounded border border-line bg-s2 p-3 text-[12px]">
              <div className="text-fg">Move your projects into Google Drive ({s.suggest.account})</div>
              <div className="mt-0.5 text-fg2">Why: {s.suggest.why}. They would go to <span className="font-mono">{s.suggest.to}</span>.</div>
              <button className={`${quiet} mt-2`} disabled={!!busy || s.set_by === "env"} onClick={proposeMove}>
                {busy === "plan" ? "Checking…" : "Review the move"}</button>
              {s.set_by === "env" && <div className="mt-1 text-fg3">MB_PROJECTS is set, so the projects folder cannot be changed here.</div>}
            </div>
          )}
          {plan && (
            <div data-move-plan className="mt-3 rounded border border-accent bg-s2 p-3 text-[12px]">
              <div className="text-fg">Copy {plan.projects.filter((p) => p.action === "copy").length} project folders ({size(plan.bytes)}) to <span className="font-mono">{plan.to}</span></div>
              <ul className="mt-1 list-disc pl-4 text-fg2">
                {plan.projects.map((p) => <li key={p.id}>{p.title}: {p.action === "copy" ? "copied and checked" : p.action === "relink" ? "its folder is not on this Mac; only the stored paths move" : `stays (${p.why})`}</li>)}
              </ul>
              <div className="mt-1 text-fg3">Each copy is checked file by file before the database changes. The old folders stay where they are.</div>
              <div className="mt-2 flex gap-2">
                <button className={primary} disabled={!!busy} onClick={move}>{busy === "move" ? "Moving…" : "Move to Google Drive"}</button>
                <button className={quiet} disabled={!!busy} onClick={() => setPlan(null)}>Cancel</button>
              </div>
            </div>
          )}
          {s.projects.length > 0 && (
            <table className="mt-4 w-full text-[12px]">
              <thead className="text-left text-[11px] uppercase text-fg3"><tr><th className="py-1">Film</th><th>Kept by</th><th>On this Mac</th><th /></tr></thead>
              <tbody>
                {s.projects.map((p) => {
                  const can = p.released && p.where === "my_drive" && p.local_bytes > 0;
                  return (
                    <tr key={p.id} data-storage-project={p.id} className="border-t border-line align-top">
                      <td className="py-2"><Link href={`/p/${p.id}?view=overview`} className="hover:text-accent">{p.title}</Link></td>
                      <td className="py-2 text-fg2">{p.where === "my_drive" ? "Google Drive" : p.where === "drive_backup" ? "Drive backup" : p.where === "cloud" ? "Cloud drive" : "This Mac"}</td>
                      <td className="py-2 tnum text-fg2">{p.exists ? `${size(p.local_bytes)} of ${size(p.bytes)}` : <span className="text-fg3">folder missing</span>}</td>
                      <td className="py-2 text-right">
                        {freeing?.id === p.id ? (
                          <span className="inline-flex flex-wrap justify-end gap-2">
                            <span className="text-fg2">Free {size(freeing.bytes)}? Files stay in Drive.</span>
                            <button className={primary} disabled={!!busy} onClick={() => free(p.id)}>{busy === `free-${p.id}` ? "Freeing…" : "Free up space"}</button>
                            <button className={quiet} onClick={() => setFreeing(null)}>Cancel</button>
                          </span>
                        ) : can ? (
                          <button data-free={p.id} className={quiet} disabled={!!busy} onClick={() => proposeFree(p.id)}>Free up space</button>
                        ) : (
                          <span className="text-[11px] text-fg3">{!p.released ? "after release" : p.where !== "my_drive" ? "needs Google Drive" : "nothing on this Mac"}</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
          <p className="mt-2 text-[11px] text-fg3">A film is released when its final cut is approved. Freeing space makes its files online-only: they stay in Google Drive and download again when opened. Settings are saved in <span className="font-mono">{s.settings_file}</span>.</p>
        </>
      )}
      {done && <div data-storage-done role="status" className="mt-3 text-[12px] text-ok">{done}</div>}
      {error && <div data-storage-error role="alert" className="mt-3 text-[12px] text-bad">{error}</div>}
    </section>
  );
}

/** The dashboard's one line about storage: shown only when projects are on this Mac alone and Drive is set up. */
export function StorageNotice() {
  const [s, setS] = useState<StorageStatus | null>(null);
  useEffect(() => { mb("storage_status", { sizes: false }).then((r) => { if (r.ok) setS(r.data as StorageStatus); }); }, []);
  if (!s || s.protected || !s.suggest) return null;
  return (
    <div data-storage-notice role="note" className="mb-4 flex flex-wrap items-center gap-2 rounded-md border border-line bg-s1 px-3 py-2 text-[12px]">
      <span style={{ color: "var(--warn)" }}>●</span>
      <span className="text-fg">Your projects are only on this Mac.</span>
      <span className="text-fg2">Google Drive is set up ({s.suggest.account}); move them there to keep a copy in the cloud.</span>
      <Link href="/settings#storage" className="ml-auto rounded border border-line px-2 py-0.5 text-fg2 hover:text-fg">Review in Settings</Link>
    </div>
  );
}
