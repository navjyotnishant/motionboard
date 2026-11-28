// Privacy disclosure review: the consent panel says "never sent" only of what the engine guarantees (no media is
// read into a prompt). Path filtering, and the credentials the engine cannot detect in typed text, are said apart
// from it. The texts come from the engine, so the panel, the API and the command line cannot drift apart.
import { execFileSync } from "node:child_process";
import path from "node:path";
import { describe, expect, it, vi } from "vitest";
import { disclose, type Sends } from "@/lib/disclosure";

const ENGINE = path.resolve(__dirname, "../../../engine");
const engine = (kind: string) => JSON.parse(execFileSync("uv", ["run", "--project", ENGINE, "python", "-c",
  `import json; from motionboard.briefing import assist; print(json.dumps(assist.sends(${JSON.stringify(kind)})))`],
{ cwd: ENGINE, encoding: "utf8" })) as { sends: Sends; disclosure: { filtered: string; caution: string } };

describe("disclose", () => {
  it("lists as never sent only what the engine marks never, and keeps the rest apart", () => {
    const d = disclose([{ content: "Lyrics text", sent: true }, { content: "Song audio, any audio file", sent: false, note: "never" }],
      { filtered: "F", caution: "C" });
    expect(d).toEqual({ never: ["Song audio, any audio file"], filtered: "F", caution: "C" });
  });

  it("refuses to show a panel without the engine's filter and caution texts", () => {
    expect(() => disclose([], undefined)).toThrow(/did not report/);
    expect(() => disclose([], { filtered: "F" })).toThrow(/did not report/);
  });

  it.each(["brief", "quick_start", "context"])("matches the engine's own %s manifest", (kind) => {
    const e = engine(kind);
    const d = disclose(e.sends, e.disclosure);
    expect(d.never).toEqual(["Song audio, any audio file", "Reference images, plates, clips, any media file"]);
    for (const never of d.never) expect(never).not.toMatch(/\b(keys?|tokens?|passwords?|paths?|folder)\b/i);
    expect(d.filtered).toMatch(/removed from the text wherever they can be recognised/);
    expect(d.filtered).toMatch(/lyrics-v2\.txt/);
    expect(d.filtered).toMatch(/plates\/inbox/);
    expect(d.filtered).toMatch(/may be sent as written/);
    expect(d.caution).toMatch(/does not look for passwords, API keys or tokens/);
    expect(d.caution).toMatch(/do not put them there/);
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
    expect(j.never).toEqual(["Song audio, any audio file", "Reference images, plates, clips, any media file"]);
    expect(j.filtered).toBe(brief.disclosure.filtered);
    expect(j.caution).toBe(brief.disclosure.caution);
    expect(JSON.stringify(j.never)).not.toMatch(/key|token|path/i);
    expect(j.sends).toEqual((kind === "quick_start" ? quick : brief).sends);
  }, 60_000);
});
