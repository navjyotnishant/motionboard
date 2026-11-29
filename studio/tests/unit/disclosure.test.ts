// Privacy disclosure review: the consent panel says "never sent" only of what the engine guarantees (no media is
// read into a prompt). Path filtering, and the credentials the engine cannot detect in typed text, are said apart
// from it. The texts come from the engine, so the panel, the API and the command line cannot drift apart.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { describe, expect, it, vi } from "vitest";
import { disclose, type Sends } from "@/lib/disclosure";

const ENGINE = path.resolve(__dirname, "../../../engine");
const engine = (kind: string) => JSON.parse(execFileSync("uv", ["run", "--project", ENGINE, "python", "-c",
  `import json; from motionboard.briefing import assist; print(json.dumps(assist.sends(${JSON.stringify(kind)})))`],
{ cwd: ENGINE, encoding: "utf8" })) as { sends: Sends; disclosure: { never: string[]; filtered: string; limits: string; caution: string } };
const MEDIA = ["Song audio, any audio file", "Reference images, plates, clips, any media file"];
// A promise that local paths never reach a model: the engine does not guarantee it (same check as the engine's tests).
const PATH_PROMISE = /\b(no|never|not)\b[^.;]{0,80}\bpaths?\b[^.;]{0,40}\b(ever|given|sent|reach)|\bpaths?\b[^.;]{0,40}\bnever\b[^.;]{0,20}\b(sent|given|reach)/i;
const D = { never: ["Song audio, any audio file"], filtered: "F", limits: "L", caution: "C" };

describe("disclose", () => {
  it("lists as never sent only what the engine marks never, and keeps the rest apart", () => {
    const d = disclose([{ content: "Lyrics text", sent: true }, { content: "Song audio, any audio file", sent: false, note: "never" }], D);
    expect(d).toEqual(D);
  });

  it("refuses to show a panel without the engine's disclosure, or when manifest and disclosure disagree", () => {
    expect(() => disclose([], undefined)).toThrow(/did not report/);
    expect(() => disclose([], { filtered: "F", caution: "C" })).toThrow(/did not report/);
    expect(() => disclose([], D)).toThrow(/disagree/);
  });

  it.each(["brief", "quick_start", "context"])("matches the engine's own %s manifest", (kind) => {
    const e = engine(kind);
    const d = disclose(e.sends, e.disclosure);
    expect(d.never).toEqual(MEDIA);
    for (const never of d.never) expect(never).not.toMatch(/\b(keys?|tokens?|passwords?|paths?|folder)\b/i);
    expect(d.filtered).toMatch(/removed from the text wherever they can be recognised/);
    for (const kind of ["file: links", "localhost", "127.x", "0.0.0.0", "[::1]", "*.local", "C:\\...", "\\\\server\\share",
      "~/...", "./...", "../...", "absolute Unix paths", "relative paths that end in a file name"]) expect(d.filtered).toContain(kind);
    expect(d.limits).toMatch(/not a guarantee/);
    expect(d.limits).toMatch(/lyrics-v2\.txt/);
    expect(d.limits).toMatch(/plates\/inbox/);
    expect(d.limits).toMatch(/may be sent as written/);
    expect(d.caution).toMatch(/does not look for passwords, API keys or tokens/);
    expect(d.caution).toMatch(/do not put them there/);
    for (const text of [d.filtered, d.limits, d.caution]) expect(text).not.toMatch(PATH_PROMISE);
  }, 60_000);
});

// ---- the API response, with the engine's real texts and the commands replaced ----
const h = vi.hoisted(() => ({ reports: {} as Record<string, unknown> }));
vi.mock("next/server", async (orig) => ({ ...(await orig<typeof import("next/server")>()), connection: async () => {} }));
vi.mock("@/lib/claude", async (orig) => ({ ...(await orig<typeof import("@/lib/claude")>()),
  claudeReady: async () => ({ ok: true, bin: "claude", version: "test" }) }));
vi.mock("@/lib/mb", async (orig) => ({ ...(await orig<typeof import("@/lib/mb")>()),
  runMb: async (args: string[]) => h.reports[args.slice(0, 2).join(" ")] }));

describe("GET /api/assist/sends", () => {
  it.each(["discover", "quick_start"])("reports never, filtered and caution apart, for %s", async (kind) => {
    const brief = engine("brief");
    const quick = engine("quick_start");
    h.reports = {
      "assist -p": { ok: true, data: { assist: "allowed", paused: false, allowed_at: "t", active: true, ...brief } },
      "concepts prompt": { ok: true, data: { prompt: "p", ...quick } },
    };
    const { GET } = await import("@/app/api/assist/sends/route");
    const r = await GET(new Request(`http://x/api/assist/sends?project_id=PROJ1&kind=${kind}`));
    const j = await r.json();
    expect(r.status).toBe(200);
    expect(j.never).toEqual(MEDIA);
    expect(j.never).toEqual(brief.disclosure.never);
    expect(j.filtered).toBe(brief.disclosure.filtered);
    expect(j.limits).toBe(brief.disclosure.limits);
    expect(j.caution).toBe(brief.disclosure.caution);
    expect(JSON.stringify(j.never)).not.toMatch(/key|token|path/i);
    expect(j.sends).toEqual((kind === "quick_start" ? quick : brief).sends);
  }, 60_000);
});

describe("the Studio's own words", () => {
  it("the consent bar and panel make no promise about paths that the engine does not make", () => {
    const src = fs.readFileSync(path.resolve(__dirname, "../../src/components/assist/Assist.tsx"), "utf8");
    const words = [...src.matchAll(/>([^<>{}]{12,})</g)].map((m) => m[1]).join(" | ");
    expect(words).not.toMatch(PATH_PROMISE);
    expect(words).toMatch(/Never audio, images or media/);
    expect(words).toMatch(/local paths are filtered/i);
  });
});
