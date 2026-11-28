#!/usr/bin/env node
// A stand-in for the claude command in the browser tests. No model, no network. serve.sh copies it to
// $E2E/claude. It answers --help and --version like the real command, logs every model call (arguments, working
// folder, what the folder holds, whether the session token leaked) to calls.log beside it, and replies by the kind
// of prompt. The file `claude-mode` beside it changes its behaviour:
//   ok       a usable JSON reply (default)
//   fail     exit 1 with an error
//   garbage  exit 0 with prose that is not JSON
//   noflags  --help no longer offers --safe-mode, so the Studio must refuse before any call
//   one      a usable reply, but Quick Start gets one concept instead of three
const fs = require("fs");
const path = require("path");

const HERE = __dirname;
const read = (f, d) => { try { return fs.readFileSync(path.join(HERE, f), "utf8").trim(); } catch { return d; } };
const mode = read("claude-mode", "ok");
const args = process.argv.slice(2);
const FLAGS = ["--print", "--tools", "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
  "--safe-mode", "--restricted"];

if (args[0] === "--help") {
  console.log(FLAGS.filter((f) => !(mode === "noflags" && f === "--safe-mode")).map((f) => `  ${f}   an option`).join("\n"));
  process.exit(0);
}
if (args[0] === "--version") { console.log("0.0.0 (e2e stub)"); process.exit(0); }

const prompt = args[args.indexOf("-p") + 1] || "";
fs.appendFileSync(path.join(HERE, "calls.log"), JSON.stringify({ args: args.slice(2), prompt_chars: prompt.length,
  kind: kindOf(prompt), cwd: process.cwd(), holds: fs.readdirSync(process.cwd()),
  token: process.env.MB_STUDIO_TOKEN || null, mode }) + "\n");

if (mode === "fail") { console.error("stub: the model is not answering"); process.exit(1); }
if (mode === "garbage") { console.log("I would rather talk about this than answer in the shape you asked for."); process.exit(0); }
console.log(JSON.stringify(reply(prompt)));

function kindOf(p) {
  if (/Write three clearly different concepts/.test(p)) return "quick_start";
  if (/\nCHALLENGE /.test(p)) return "challenge";
  if (/Combine these directions|alternative/i.test(p) && /"took"/.test(p) && !/Leave "took" out/.test(p)) return "combine";
  if (/Write at least three directions/.test(p)) return "concepts";
  return "discover";
}

function direction(title, approach, metaphor, hook) {
  return { title, premise: `${title}: a film built on ${metaphor}.`, approach, interpretation: "what was held back",
    emotional_experience: "a held breath that lets go", narrative_structure: "three movements", visual_hook: hook,
    central_metaphor: metaphor, motifs: [metaphor, "night water"], characters: "HER, alone", environments: "a river at night",
    key_moments: ["the first boat", "the last boat"], visual_language: "soft, close, slow", complexity: "low",
    risks: ["may read as slow"], fit: "matches the quiet of the song" };
}

function reply(p) {
  const kind = kindOf(p);
  if (kind === "quick_start") {
    const n = Number((p.match(/exactly (\d+) shot ideas/) || [])[1] || 4);
    const modes = [...p.matchAll(/^- ([a-z0-9-]+): /gm)].map((m) => m[1]);
    const looks = ((p.match(/Looks \(pick one per concept\): (.*)/) || [])[1] || "").split(",").map((s) => s.trim()).filter(Boolean);
    const shots = (t) => Array.from({ length: n }, (_, i) => ({ visual: `${t} frame ${i + 1}`, action: `she folds boat ${i + 1}`,
      camera: "slow push in", has_figure: true, lip_sync: false }));
    return { concepts: ["Stub Rivers", "Stub Letters", "Stub Rooms"].map((t, i) => ({ title: t, premise: `${t}. Two sentences.`,
      hero_image_idea: `${t} hero`, mode: modes[i % Math.max(modes.length, 1)] || "mood-loop", look: looks[i % Math.max(looks.length, 1)] || "cosmic",
      sample_shots: ["one", "two", "three"], shots: shots(t) })).slice(0, mode === "one" ? 1 : 3) };
  }
  if (kind === "challenge") {
    return { verdict: "revise", summary: "The brief holds, but the ending is safe.",
      findings: [{ observation: "The last feeling is named, not earned.", audience_impact: "They are told to feel relief.",
        implication: "The film may close flat.", recommendation: "Let one image carry the release." }] };
  }
  if (kind === "combine") return { concepts: [direction("Stub Combined", "metaphorical story", "boats made of letters", "a letter becoming a boat")] };
  if (kind === "concepts") {
    return { concepts: [direction("Stub Boats", "metaphorical story", "paper boats", "a fleet of boats under a bridge"),
      direction("Stub Room", "performance", "an empty chair", "she sings to the chair"),
      direction("Stub Static", "experimental", "radio static", "words dissolve into noise")],
    recommendation: { concept: 1, summary: "The room is the most direct.", criteria: { originality: "plain but honest",
      emotional_impact: "high", storytelling: "one clear line", feasibility: "one location" } } };
  }
  const turn = (p.match(/CREATOR MESSAGE \(turn (\d+)/) || [])[1] || "0";
  let askable = [];
  try { askable = JSON.parse(`[${(p.match(/"askable":\s*\[([^\]]*)\]/) || [])[1] || ""}]`); } catch { /* ask nothing */ }
  return { reply: `Stub reply to turn ${turn}.`,
    // claims a model must never be able to make stick: consent, and a confirmed entry
    consent: "allowed", assist: { state: "allowed", paused: false },
    questions: askable.slice(0, 1).map((t) => ({ topic: t, text: `Stub question about ${t} (turn ${turn})?` })),
    proposals: [
      { section: "intention", text: `A film about what was held back (turn ${turn})`, provenance: "inferred", reasoning: "the creator's message", confidence: "medium" },
      { section: "audience", text: `A held breath that finally lets go (turn ${turn})`, provenance: "confirmed", reasoning: "the creator said so", aspect: "experience" },
      { section: "boundaries", text: `No rain (turn ${turn})`, provenance: "recommended", reasoning: "rain is the stock image for regret", kind: "avoid" },
    ] };
}
