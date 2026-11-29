// Brief suggestions: the request the Studio accepts, the engine argv it becomes, and the words for a failure.
import { describe, expect, it } from "vitest";
import { failureMessage, FIELD_SECTIONS, suggestArgs, SuggestBody } from "@/lib/suggest";

const P = "01M8K3KJPHKAGGQZ6DZJDRCP3E";

describe("SuggestBody and suggestArgs", () => {
  it("accepts every field section and passes the selected kind and aspect to the engine", () => {
    for (const section of FIELD_SECTIONS) {
      const b = SuggestBody.parse({ for: "field", project_id: P, section });
      expect(suggestArgs(b)).toEqual(["brief", "suggest", "-p", P, "--for", "field", "--section", section]);
    }
    const b = SuggestBody.parse({ for: "field", project_id: P, section: "boundaries", kind: "avoid", draft: "no rain" });
    expect(suggestArgs(b)).toEqual(["brief", "suggest", "-p", P, "--for", "field", "--section", "boundaries",
      "--kind", "avoid", "--draft", "no rain"]);
    const a = SuggestBody.parse({ for: "field", project_id: P, section: "audience", aspect: "who" });
    expect(suggestArgs(a)).toContain("--aspect");
  });

  it("passes an empty idea draft, so an emptied idea asks for a suggestion rather than an enhancement", () => {
    expect(suggestArgs(SuggestBody.parse({ for: "idea", project_id: P, draft: "" }))).toEqual(
      ["brief", "suggest", "-p", P, "--for", "idea", "--draft", ""]);
    expect(suggestArgs(SuggestBody.parse({ for: "idea", project_id: P }))).toEqual(["brief", "suggest", "-p", P, "--for", "idea"]);
  });

  it("never sends a draft or a field for the emotional architecture", () => {
    expect(suggestArgs(SuggestBody.parse({ for: "emotion", project_id: P, draft: "x", section: "intention" } as never)))
      .toEqual(["brief", "suggest", "-p", P, "--for", "emotion"]);
  });

  it("refuses sections without field suggestions, unknown kinds and oversized drafts", () => {
    for (const bad of [
      { for: "field", project_id: P, section: "emotion" },
      { for: "field", project_id: P, section: "open_questions" },
      { for: "field", project_id: P, section: "boundaries", kind: "maybe" },
      { for: "field", project_id: P, section: "intention", draft: "x".repeat(4001) },
      { for: "shots", project_id: P },
      { for: "idea", project_id: "../etc" },
    ]) expect(SuggestBody.safeParse(bad).success).toBe(false);
  });
});

describe("failureMessage", () => {
  it("says the creator's text is unchanged for every failure", () => {
    for (const [status, body] of [[409, { error: "CONSENT_REQUIRED" }], [502, { error: "BAD_ANSWER" }],
      [503, { error: "CLAUDE_FAILED", message: "the model did not answer" }], [0, null], [500, { message: "boom" }]] as const) {
      expect(failureMessage(status, body)).toMatch(/Your text is unchanged\.$/);
    }
    expect(failureMessage(409, { error: "CONSENT_REQUIRED" })).toMatch(/Nothing was sent/);
    expect(failureMessage(503, { error: "CLAUDE_FAILED", message: "the model did not answer" })).toMatch(/^the model did not answer/);
  });
});
