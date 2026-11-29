// One pipeline for every assisted route (contracts/studio.md): the engine writes the prompt (and checks consent),
// the restricted helper carries it to the model, the engine validates and stores the reply. This file writes no
// brief state: only `mb` does, and its ingest is one transaction, so a failure anywhere leaves nothing partial.
import "server-only";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { NextResponse } from "next/server";
import { askClaude, HTTP_STATUS } from "./claude";
import { runMb, type Report } from "./mb";

export const MODEL_NAME = "claude (local command, restricted)";

export function failure(status: number, error: string, message: string, extra: Record<string, unknown> = {}) {
  return NextResponse.json({ error, message, ...extra }, { status });
}

/** An engine refusal as a response: consent first, then everything else as the engine said it. */
export function engineRefusal(report: Report) {
  const code = report.error?.code || "INTERNAL";
  if (code === "CONSENT_REQUIRED") {
    return failure(409, code, report.error?.message || "AI assistance is not active for this project",
      { sends: report.data.sends, assist: report.data.assist, paused: report.data.paused });
  }
  return failure(code === "NOT_FOUND" ? 404 : 422, code, report.error?.message || "the engine refused",
    { hint: report.error?.hint, data: report.data });
}

async function withReplyFile<T>(text: string, fn: (file: string) => Promise<T>): Promise<T> {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "mb-reply-"));
  try {
    const file = path.join(dir, "reply.txt");
    fs.writeFileSync(file, text);
    return await fn(file);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

/**
 * Prompt, restricted call, ingest. `promptArgs` and `ingestArgs` are engine argv; the reply file is appended to
 * the ingest. A reply the engine cannot read is asked for once more, then reported as BAD_ANSWER.
 */
export async function assisted(promptArgs: string[], ingestArgs: (prompt: Report) => string[]): Promise<Response> {
  const prompt = await runMb(promptArgs);
  if (!prompt.ok) return engineRefusal(prompt);
  let last: Report | null = null;
  for (let attempt = 0; attempt < 2; attempt++) {
    const answer = await askClaude(String(prompt.data.prompt));
    if (!answer.ok) return failure(HTTP_STATUS[answer.code], answer.code, answer.message);
    const stored = await withReplyFile(answer.text, (file) =>
      runMb([...ingestArgs(prompt), "--file", file, "--model", MODEL_NAME]));
    if (stored.ok) return NextResponse.json({ ok: true, report: stored });
    if (stored.error?.code !== "INVALID_INPUT" || (stored.data as { duplicate?: boolean }).duplicate) {
      return engineRefusal(stored);
    }
    last = stored;
  }
  return failure(502, "BAD_ANSWER", `Claude's answer was not usable: ${last?.error?.message || ""}`.trim(),
    { hint: last?.error?.hint });
}

/**
 * A preview the creator asked for (a field suggestion, an enhanced idea, a proposed emotional arc): prompt, one
 * restricted call, the engine's check of the reply. Nothing is stored, so there is no ingest and no retry: one
 * click is one model call, and an unusable answer is reported as BAD_ANSWER for the creator to regenerate.
 */
export async function previewed(args: string[]): Promise<Response> {
  const prompt = await runMb(args);
  if (!prompt.ok) return engineRefusal(prompt);
  const answer = await askClaude(String(prompt.data.prompt));
  if (!answer.ok) return failure(HTTP_STATUS[answer.code], answer.code, answer.message);
  const checked = await withReplyFile(answer.text, (file) => runMb([...args, "--reply", file]));
  if (checked.ok) return NextResponse.json({ ok: true, suggestion: checked.data, prompt: String(prompt.data.prompt),
    not_verified: checked.not_verified });
  if (checked.error?.code === "INVALID_INPUT") {
    return failure(502, "BAD_ANSWER", `Claude's answer was not usable: ${checked.error.message}`, { hint: checked.error.hint });
  }
  return engineRefusal(checked);
}
