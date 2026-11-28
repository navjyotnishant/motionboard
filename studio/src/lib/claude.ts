// The one way the Studio calls a model: the creator's local `claude` command, restricted (research R19, R23).
//
// Every call has no built-in tools, no MCP servers, no skills, no session persistence and no user, project or
// plugin customisation (hooks included), runs in an empty temporary folder, and gets the prompt as its only
// input. No file path is passed. The helper fails closed:
//   CLAUDE_MISSING       the command is not on this Mac
//   CLAUDE_UNRESTRICTED  the command does not offer every restriction, or refused them: no call is made
//   CLAUDE_UNVERIFIED    the behavioural security test has not passed for this command version: no call is made
//   CLAUDE_FAILED        the restricted call ran and failed or timed out
// There is no unrestricted fallback, and nothing here exports one. No other Studio file starts the command;
// tests/unit/claude-runner.test.ts asserts both.
import "server-only";
import { execFile } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

/** Appended to every call, in this order. Changing this list invalidates the recorded verification. */
export const RESTRICTIONS: readonly string[] = [
  "--tools", "",                  // no built-in tools: no shell, no file read or write, no web
  "--strict-mcp-config",          // with no --mcp-config: no MCP server from any source
  "--disable-slash-commands",     // no skills
  "--no-session-persistence",     // nothing saved, nothing resumable
  "--safe-mode",                  // no hooks, plugins, CLAUDE.md, custom commands or agents
  "--restricted",                 // ignore user, project and local settings files
];
/** Every flag the command's help must list before any call is made. */
export const REQUIRED_FLAGS: readonly string[] = ["--print", ...RESTRICTIONS.filter((f) => f.startsWith("--"))];
export const TIMEOUT_MS = 180_000;

export type ClaudeCode = "CLAUDE_MISSING" | "CLAUDE_UNRESTRICTED" | "CLAUDE_UNVERIFIED" | "CLAUDE_FAILED";
export const HTTP_STATUS: Record<ClaudeCode, number> = {
  CLAUDE_MISSING: 424, CLAUDE_UNRESTRICTED: 424, CLAUDE_UNVERIFIED: 424, CLAUDE_FAILED: 502,
};
export type ClaudeFailure = { ok: false; code: ClaudeCode; message: string };
export type ClaudeReply = { ok: true; text: string; version: string };
export type ClaudeReady = { ok: true; bin: string; version: string };

/** The arguments of a call. The prompt is the only input; everything after it is a restriction. */
export const restrictedArgs = (prompt: string): string[] => ["-p", prompt, ...RESTRICTIONS];

const home = () => {
  const h = process.env.MB_HOME || "~/.motionboard";
  return h.startsWith("~") ? path.join(os.homedir(), h.slice(1)) : h;
};
/** Written only by the behavioural security test when it passes (tests/security). */
export const verificationPath = () => path.join(home(), "claude-restrictions.json");
export type Verification = { version: string; restrictions: string[]; passed_at: string };

const fail = (code: ClaudeCode, message: string): ClaudeFailure => ({ ok: false, code, message });

function find(): string | null {
  const forced = process.env.MB_CLAUDE_BIN;
  if (forced) return forced !== "none" && fs.existsSync(forced) ? forced : null;
  const dirs = (process.env.PATH || "").split(path.delimiter).concat(["/opt/homebrew/bin", "/usr/local/bin",
    path.join(os.homedir(), ".claude", "local"), path.join(os.homedir(), ".local", "bin")]);
  for (const d of dirs) {
    const p = path.join(d, "claude");
    if (d && fs.existsSync(p)) return p;
  }
  return null;
}

type Ran = { code: number | null; stdout: string; stderr: string; error: string | null };
function run(bin: string, args: string[], cwd: string, timeout: number): Promise<Ran> {
  // The session token never reaches the command's environment.
  const env = { ...process.env };
  delete env.MB_STUDIO_TOKEN;
  return new Promise((resolve) => {
    execFile(bin, args, { cwd, timeout, maxBuffer: 8 << 20, env }, (err, stdout, stderr) => {
      const code = err ? (typeof (err as { code?: unknown }).code === "number" ? (err as { code: number }).code : null) : 0;
      resolve({ code, stdout: String(stdout), stderr: String(stderr), error: err ? err.message : null });
    });
  });
}

async function emptyFolder<T>(fn: (dir: string) => Promise<T>): Promise<T> {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "mb-claude-"));
  try {
    return await fn(dir);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

/**
 * Can a restricted call be made right now? Reads the command's own help and version; makes no model call.
 * The UI uses this to disable assisted controls with the reason.
 */
export async function claudeReady(): Promise<ClaudeReady | ClaudeFailure> {
  const bin = find();
  if (!bin) {
    return fail("CLAUDE_MISSING", "This needs Claude Code on this Mac (the claude command). Everything can still be "
      + "written by hand.");
  }
  return emptyFolder(async (dir) => {
    const help = await run(bin, ["--help"], dir, 20_000);
    if (help.code !== 0 || !help.stdout.trim()) {
      return fail("CLAUDE_UNRESTRICTED", "The claude command's options could not be read, so its restrictions "
        + "cannot be checked. No call was made.");
    }
    const listed = new Set(help.stdout.match(/--[a-z][a-z-]+/g) || []);
    const missing = REQUIRED_FLAGS.filter((f) => !listed.has(f));
    if (missing.length) {
      return fail("CLAUDE_UNRESTRICTED", `This claude command does not offer ${missing.join(", ")}, so a call could `
        + "not be kept away from tools and files. No call was made. Update Claude Code, or write by hand.");
    }
    const ver = await run(bin, ["--version"], dir, 20_000);
    const version = ver.stdout.trim().split("\n")[0] || "";
    if (ver.code !== 0 || !version) {
      return fail("CLAUDE_UNRESTRICTED", "The claude command's version could not be read. No call was made.");
    }
    let record: Verification | null = null;
    try {
      record = JSON.parse(fs.readFileSync(verificationPath(), "utf8")) as Verification;
    } catch { /* no record: not verified */ }
    const same = !!record && record.version === version && Array.isArray(record.restrictions)
      && record.restrictions.length === RESTRICTIONS.length && record.restrictions.every((x, i) => x === RESTRICTIONS[i]);
    if (!same) {
      return fail("CLAUDE_UNVERIFIED", `Assisted features are off: the behavioural security test has not passed for `
        + `${version} with the current restrictions. No call was made. Everything can still be written by hand.`);
    }
    return { ok: true as const, bin, version };
  });
}

/** One restricted model call. The prompt is the only input. */
export async function askClaude(prompt: string): Promise<ClaudeReply | ClaudeFailure> {
  const ready = await claudeReady();
  if (!ready.ok) return ready;
  return emptyFolder(async (dir) => {
    const out = await run(ready.bin, restrictedArgs(prompt), dir, TIMEOUT_MS);
    if (out.code === 0 && out.stdout.trim()) return { ok: true as const, text: out.stdout, version: ready.version };
    const said = (out.stderr || out.error || "no output").slice(-400);
    if (/unknown option|unrecognized option|invalid option|unknown argument/i.test(said)) {
      return fail("CLAUDE_UNRESTRICTED", `The claude command refused a restriction, so no model call was made: ${said}`);
    }
    return fail("CLAUDE_FAILED", `Claude did not answer: ${said}`);
  });
}

/** The outermost JSON object in a reply. Throws when there is none. */
export function extractJson(text: string): unknown {
  const start = text.indexOf("{");
  const end = text.lastIndexOf("}");
  if (start < 0 || end <= start) throw new Error("no JSON in the answer");
  return JSON.parse(text.slice(start, end + 1));
}
