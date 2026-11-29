# Handoff contract: Creative Brief to the crew and to the Art Direction Bible

## What each role reads

Every role reads the approved brief, and all other project material, through `mb assist context -p ID --for ROLE`, which needs the project's active consent (research R24). A draft or a pending revision is never handed off. The creator can read the same brief at any time with `mb brief show`.

| Role | Reads most | Uses it for |
|---|---|---|
| Writer | intention, audience, emotion, direction, boundaries | words that serve the intention; defers its own three-concept step to the brief's selected direction |
| Composer | emotion (with time ranges), audience, production | where the music should lift, hold or break |
| Emotional editor | emotion, intention, open questions | its own reading in `emotion.md`, then reviews of board and cut against the intended arc; it may disagree and say so |
| Director | all | treatment and storyboard; the selected direction and the boundaries are the brief it is held to |
| Production designer | direction, metaphor, characters, boundaries | the Art Direction Bible (below) |
| Cinematographer | boundaries, production | what must not appear; what the machine can and cannot do |
| Editor | emotion, audience | rhythm and where the feeling must turn |

## Consent in chat skills

Every crew skill that reads project material or does AI-assisted creative work begins with the same step, word for word, kept in one shared snippet:

1. Run `mb assist check -p <id> --json`.
2. If it succeeds, continue. Do not ask.
3. If it fails, tell the creator what Motionboard gives the model for this project (text and numbers) and what it never gives (audio, images, video or any other media file). Say that local file paths are filtered out of the text where they can be recognised, though a bare file name or a relative folder with no file name may be sent as written, and that anything they type is sent as written, so they should keep passwords, API keys and tokens out of it; then ask once. Only on their explicit yes, run `mb assist -p <id> --allow --note "<their words>"`. On no, stop reading project material and say what can still be done by hand.
4. Get material only with `mb assist context -p <id> --for <role>`. Never read lyrics, story, treatment, brief or other project files directly, and never load audio, images or video into the conversation. Open media on the creator's Mac for them to look at.
5. If the creator says to pause or stop using AI for the project, run `--pause` or `--decline` with their words and stop.

A skill never grants consent on its own judgment, never treats a model's text as consent, and never asks again while consent is active. `mb-setup` and `mb-studio` read no project material and are exempt. Before a project exists, a skill works only with what the creator types or pastes into the chat.

## How entries bind

| Provenance | To the crew |
|---|---|
| confirmed | Direction. A confirmed non-negotiable or avoid is binding; a strong preference is followed unless the role states a compelling reason to the creator; creative freedom is theirs. |
| inferred | Motionboard's reading, with its reasoning and confidence. Useful, not binding. A role that relies on one says so. |
| recommended | Not direction. Shown so the role can see what was proposed and not accepted yet. |
| rejected | Not handed off. |
| open question | A decision the creator left open. A role may propose an answer to the creator; it never decides it silently. |

No role changes the brief. A role that wants a change asks the creator, who revises it. The readable brief groups entries under these headings in every section, in this order, so a reading is never mistaken for direction: Confirmed by the creator; Motionboard's reading; Suggested, not accepted; Open.

## Brief to Bible

Two artifacts, never merged (spec, "Two artifacts, two questions").

`mb art seed -p ID --from-brief --out art-seed.json` needs an approved brief and writes:

```json
{"kind": "motionboard.art-seed.v1",
 "from_brief_version": 2,
 "identity": {
   "concept":             {"value": "...", "from": "direction", "entry": "E12"},
   "premise":             {"value": "...", "from": "direction", "entry": "E13"},
   "emotional_intention": {"value": "...", "from": "emotion",   "entry": "E20"},
   "audience_experience": {"value": null,  "from": null,        "entry": null},
   "central_metaphor":    {"value": "...", "from": "metaphor",  "entry": "E15"},
   "song_relationship":   {"value": null,  "from": null,        "entry": null}},
 "carry_forward": {"non_negotiable": ["..."], "avoid": ["..."], "strong_preference": ["..."],
                   "characters": ["..."], "production": ["..."]},
 "for_reference_only": {
   "readings": [{"field": "audience_experience", "text": "...", "entry": "E07", "confidence": "medium",
                 "reasoning": "..."}],
   "open_questions": ["..."]},
 "not_filled": ["world", "materials", "objects", "color", "lighting", "camera", "motifs", "motion", "constraints"]}
```

Rules:

- `identity` and `carry_forward` are filled from **confirmed** entries of the **approved** brief only. A field with no confirmed entry is `null`.
- Inferred entries appear only under `for_reference_only.readings`, labelled as Motionboard's reading, for the designer to raise with the creator. Recommended and rejected entries are not in the file at all.
- It fills only the Bible's identity section. World, materials, colour, light, camera, motifs as designs and motion grammar are the production designer's work.
- `carry_forward` is for the designer to read; it is not Bible content.
- The command writes this one file and nothing else. It creates, changes, submits or approves no `art_direction` row, in any state, and runs no other command.
- The file is not a Bible: `mb art draft --file art-seed.json` refuses it by its `kind`. The designer writes the Bible and saves it with `mb art draft`, and the creator approves it, as in Feature 003.
- A Bible draft saved while an approved brief exists records that brief version (`art_direction.brief_id`). A Bible saved with no approved brief records none.

## When the brief changes later

- A newer approved brief does not change the Bible, the board, any prompt or any asset. No Bible version is created, regenerated, re-approved or marked for redo.
- `mb art show`, `mb art check` and the Art view report `brief_version` and `brief_newer`.
- `mb brief approve` on a revision lists what changed and, when a Bible exists, says which brief version it was built on and which changed sections the Bible's identity drew from.
- The creator decides whether the Bible needs a revision. If so, the designer revises it through Feature 003's draft and approval, and the new Bible version records the newer brief.

## Storyboard

- A project with a brief and no approved version: `mb draft` refuses.
- After approval the director drafts with the existing commands (`mb draft --shots-file`). This feature does not generate a storyboard from a brief.
- Projects with no brief, including every project made before this feature and every template quick start: unchanged.

## As built (Phases 4 to 6, 2026-11-28)

- The bundle of `mb assist context` also carries `documents`: the crew's own working documents in the project folder (`story.md`, `treatment.md`, `emotion.md`, `music.md`, `brief.md`, `script.txt`), as text. A role writes its document; the next role reads it through its bundle, not from the file.
- `song_relationship` is never filled by the starter: no brief section states it. The creator's confirmed intention is listed under `carry_forward.intention` instead.
- `concept` is the first confirmed entry of the brief's direction section and `premise` the second. The selected concept's own text is not used, because the creator selected it but did not write it.
- `brief_newer` is also true for a Bible that was made before the project had any approved brief.
- Tests for emotional architecture and boundaries (T028) live in `engine/tests/unit/test_brief_concepts.py`.
- The skill conformance test checks text. It catches a missing or changed consent step, an engine command before it, a direct read of a crew document, an instruction for the model to view, hear or stage media, and a consent grant outside the shared step. It cannot catch every wording.
