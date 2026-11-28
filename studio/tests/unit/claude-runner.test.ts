// T044: every Studio model call goes through one restricted helper, and it fails closed (FR-048, FR-050, SC-013,
// SC-015). Always run, no model: a stand-in command in a temporary folder records how it was called.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import * as claude from "@/lib/claude";
import { askClaude, claudeReady, extractJson, REQUIRED_FLAGS, restrictedArgs, RESTRICTIONS, verificationPath } from "@/lib/claude";

const SRC = path.resolve(__dirname, "../../src");
const VERSION = "9.9.9 (Stand-in)";
let base: string, bin: string, log: string;
const saved = { ...process.env };

// The stand-in: prints help and a version like the real command, and for anything else records its arguments,
// working folder and what that folder holds, then answers as STUB_MODE says.
const STANDIN = `#!/usr/bin/env node
const fs = require("fs");
const a = process.argv.slice(2);
if (a[0] === "--help") {
  if (process.env.STUB_HELP === "fail") process.exit(3);
  console.log((process.env.STUB_FLAGS || "").split(",").map((f) => "  " + f + "   something").join("\\n"));
  process.exit(0);
}
if (a[0] === "--version") { console.log(process.env.STUB_VERSION || ""); process.exit(0); }
fs.appendFileSync(process.env.STUB_LOG, JSON.stringify({ args: a, cwd: process.cwd(), holds: fs.readdirSync(process.cwd()),
  token: process.env.MB_STUDIO_TOKEN || null }) + "\\n");
const mode = process.env.STUB_MODE || "ok";
if (mode === "fail") { console.error("rate limited"); process.exit(1); }
if (mode === "refuse") { console.error("error: unknown option '--safe-mode'"); process.exit(1); }
if (mode === "silent") process.exit(0);
console.log('Here you go: {"reply": "ok", "questions": [], "proposals": []}');
`;

const calls = () => (fs.existsSync(log) ? fs.readFileSync(log, "utf8").trim().split("\n").filter(Boolean).map((l) => JSON.parse(l)) : []);
const verify = (over: Partial<claude.Verification> = {}) =>
  fs.writeFileSync(verificationPath(), JSON.stringify({ version: VERSION, restrictions: [...RESTRICTIONS], passed_at: "t", ...over }));

beforeAll(() => {
  base = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "mb-runner-")));
  bin = path.join(base, "claude");
  log = path.join(base, "calls.log");
  fs.writeFileSync(bin, STANDIN, { mode: 0o755 });
});
afterAll(() => { process.env = saved; fs.rmSync(base, { recursive: true, force: true }); });
beforeEach(() => {
  fs.rmSync(log, { force: true });
  fs.rmSync(path.join(base, "home"), { recursive: true, force: true });
  fs.mkdirSync(path.join(base, "home"));
  process.env = { ...saved, MB_HOME: path.join(base, "home"), MB_CLAUDE_BIN: bin, STUB_LOG: log, STUB_VERSION: VERSION,
    STUB_FLAGS: REQUIRED_FLAGS.join(","), MB_STUDIO_TOKEN: "session-secret" };
  verify();
});

describe("a restricted call", () => {
  it("carries the full restriction set, the prompt as its only input, and no file path", async () => {
    const r = await askClaude("PROMPT TEXT with /Users/someone/secret.txt named inside");
    expect(r.ok && r.text).toContain('"reply": "ok"');
    const [c] = calls();
    expect(calls()).toHaveLength(1);
    expect(c.args).toEqual(["-p", "PROMPT TEXT with /Users/someone/secret.txt named inside", ...RESTRICTIONS]);
    expect(c.args.slice(2)).toEqual(["--tools", "", "--strict-mcp-config", "--disable-slash-commands",
      "--no-session-persistence", "--safe-mode", "--restricted"]);
    for (const banned of ["--mcp-config", "--add-dir", "--settings", "--allowedTools", "--allowed-tools",
      "--dangerously-skip-permissions", "--resume", "--continue", "--plugin-dir", "--system-prompt-file"]) {
      expect(c.args).not.toContain(banned);
    }
    // nothing after the prompt is a path, and the tool list is empty
    expect(c.args.slice(2).filter((x: string) => x.includes("/") || x.includes("~"))).toEqual([]);
    expect(c.args[c.args.indexOf("--tools") + 1]).toBe("");
  });

  it("runs in an empty temporary folder that is gone afterwards, without the session token", async () => {
    await askClaude("p");
    const [c] = calls();
    expect(c.holds).toEqual([]);
    expect(c.cwd.startsWith(fs.realpathSync(os.tmpdir()))).toBe(true);
    expect(path.basename(c.cwd)).toMatch(/^mb-claude-/);
    expect(fs.existsSync(c.cwd)).toBe(false);
    expect(c.cwd).not.toContain("motionboard");
    expect(c.token).toBeNull();
  });

  it("is the same call for every kind of prompt", async () => {
    for (const p of ["discover prompt", "Write three clearly different concepts", "CHALLENGE the brief"]) await askClaude(p);
    expect(calls().map((c) => c.args.slice(2))).toEqual([[...RESTRICTIONS], [...RESTRICTIONS], [...RESTRICTIONS]]);
    expect(restrictedArgs("x")).toEqual(["-p", "x", ...RESTRICTIONS]);
  });
});

describe("failing closed", () => {
  const refused = async (code: claude.ClaudeCode) => {
    const r = await askClaude("p");
    expect(r.ok).toBe(false);
    expect(!r.ok && r.code).toBe(code);
    expect(!r.ok && r.message.length).toBeGreaterThan(10);
    return r;
  };

  it("makes no call when the command is missing", async () => {
    process.env.MB_CLAUDE_BIN = "none";
    await refused("CLAUDE_MISSING");
    process.env.MB_CLAUDE_BIN = path.join(base, "not-there");
    await refused("CLAUDE_MISSING");
    expect(calls()).toEqual([]);
  });

  it.each(REQUIRED_FLAGS.filter((f) => f !== "--print"))("makes no call when the command does not offer %s", async (flag) => {
    process.env.STUB_FLAGS = REQUIRED_FLAGS.filter((f) => f !== flag).join(",");
    const r = await refused("CLAUDE_UNRESTRICTED");
    expect(!r.ok && r.message).toContain(flag);
    expect(calls()).toEqual([]);
  });

  it("makes no call when the command's options or version cannot be read", async () => {
    process.env.STUB_HELP = "fail";
    await refused("CLAUDE_UNRESTRICTED");
    delete process.env.STUB_HELP;
    process.env.STUB_FLAGS = "";
    await refused("CLAUDE_UNRESTRICTED");
    process.env.STUB_FLAGS = REQUIRED_FLAGS.join(",");
    process.env.STUB_VERSION = "";
    await refused("CLAUDE_UNRESTRICTED");
    expect(calls()).toEqual([]);
  });

  it("makes no call until the behavioural security test has passed for this version and these restrictions", async () => {
    fs.rmSync(verificationPath());
    await refused("CLAUDE_UNVERIFIED");
    verify({ version: "9.9.8 (Stand-in)" });
    await refused("CLAUDE_UNVERIFIED");
    verify({ restrictions: RESTRICTIONS.filter((x) => x !== "--safe-mode") });
    await refused("CLAUDE_UNVERIFIED");
    verify({ restrictions: [...RESTRICTIONS, "--mcp-config"] });
    await refused("CLAUDE_UNVERIFIED");
    fs.writeFileSync(verificationPath(), "not json");
    await refused("CLAUDE_UNVERIFIED");
    expect(calls()).toEqual([]);
    expect((await claudeReady()).ok).toBe(false);
    verify();
    expect((await claudeReady()).ok).toBe(true);
    expect(calls()).toEqual([]); // being ready is a check, not a call
  });

  it("reports a failed or silent call and never retries it another way", async () => {
    process.env.STUB_MODE = "fail";
    const r = await refused("CLAUDE_FAILED");
    expect(!r.ok && r.message).toContain("rate limited");
    process.env.STUB_MODE = "silent";
    await refused("CLAUDE_FAILED");
    expect(calls()).toHaveLength(2);
    expect(calls().every((c) => JSON.stringify(c.args.slice(2)) === JSON.stringify([...RESTRICTIONS]))).toBe(true);
  });

  it("treats a refused restriction as unrestricted, with exactly one attempt and no weaker second one", async () => {
    process.env.STUB_MODE = "refuse";
    const r = await refused("CLAUDE_UNRESTRICTED");
    expect(!r.ok && r.message).toContain("--safe-mode");
    expect(calls()).toHaveLength(1);
    expect(calls()[0].args.slice(2)).toEqual([...RESTRICTIONS]);
  });
});

describe("nothing else in the Studio starts the command", () => {
  const files = (dir: string): string[] => fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? files(path.join(dir, e.name)) : /\.(ts|tsx)$/.test(e.name) ? [path.join(dir, e.name)] : []);
  const all = files(SRC).map((f) => ({ rel: path.relative(SRC, f), text: fs.readFileSync(f, "utf8") }));
  const where = (re: RegExp) => all.filter((f) => re.test(f.text)).map((f) => f.rel).sort();

  it("only three files can start a process, and only the helper knows the claude command", () => {
    expect(where(/node:child_process|["']child_process["']/)).toEqual(["lib/claude.ts", "lib/mb.ts", "lib/memory.ts"]);
    expect(where(/MB_CLAUDE_BIN/)).toEqual(["lib/claude.ts"]);
    expect(where(/["'`]claude["'`]/)).toEqual(["lib/claude.ts"]);
    expect(where(/\bexecFile\w*\(|\bspawn\w*\(|\bexec\(/).filter((f) => !f.startsWith("lib/"))).toEqual([]);
    const text = (rel: string) => all.find((f) => f.rel === rel)!.text;
    expect(text("lib/mb.ts")).not.toMatch(/claude/i);
    expect(text("lib/memory.ts")).not.toMatch(/claude/i);
  });

  it("the helper exports one way to call a model, the restricted one", () => {
    expect(Object.keys(claude).sort()).toEqual(["HTTP_STATUS", "REQUIRED_FLAGS", "RESTRICTIONS", "TIMEOUT_MS", "askClaude",
      "claudeReady", "extractJson", "restrictedArgs", "verificationPath"]);
    const src = all.find((f) => f.rel === "lib/claude.ts")!.text;
    // one place builds the arguments of a model call, and it always appends the restrictions
    expect(src.match(/restrictedArgs\(prompt\)/g)).toHaveLength(1);
    expect(src.match(/run\(ready\.bin,/g)).toHaveLength(1);
    expect(src).toMatch(/\["-p", prompt, \.\.\.RESTRICTIONS\]/);
    // no second, weaker way to call: nothing is exported or named for skipping the restrictions
    expect(src).not.toMatch(/\b(allow|skip|without|no)_?[Rr]estrictions?\b|\bunrestricted(Args|Call|Ask)\b/);
  });

  it("every model route, Quick Start included, goes through the helper", () => {
    const routes = all.filter((f) => /^app\/api\/.*route\.ts$/.test(f.rel));
    const model = routes.filter((f) => /askClaude|assisted\(/.test(f.text)).map((f) => f.rel).sort();
    expect(model).toEqual(["app/api/brainstorm/route.ts", "app/api/brief/challenge/route.ts",
      "app/api/brief/concepts/route.ts", "app/api/brief/turn/route.ts"]);
    for (const f of routes) expect(f.text, f.rel).not.toMatch(/child_process|execFile|spawn\(/);
    expect(where(/askClaude\(/)).toEqual(["app/api/brainstorm/route.ts", "lib/assisted.ts", "lib/claude.ts"]);
    // the old unrestricted Quick Start path is gone
    const quick = all.find((f) => f.rel === "app/api/brainstorm/route.ts")!.text;
    expect(quick).not.toMatch(/\["-p", prompt\]|os\.tmpdir|which\(|prompts\/brainstorm/);
    expect(quick).toMatch(/"concepts", "prompt"/);
    expect(fs.existsSync(path.join(SRC, "lib/prompts"))).toBe(false);
    // and no component or page builds a prompt or calls a model itself
    expect(where(/brainstormPrompt|You are helping a creator/)).toEqual([]);
  });

  it("consent is read from the engine and written only through the bridge", () => {
    expect(where(/INSERT INTO project_assist|UPDATE project_assist|DELETE FROM project_assist/)).toEqual([]);
    expect(where(/localStorage[^\n]*(assist|consent)/i)).toEqual([]);
  });
});

describe("extractJson", () => {
  it("takes the outermost object and refuses prose", () => {
    expect(extractJson('sure: {"a": {"b": 1}} done')).toEqual({ a: { b: 1 } });
    expect(() => extractJson("no json here")).toThrow();
  });
});
