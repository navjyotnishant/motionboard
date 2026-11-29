# Quickstart: Creative Briefing (planned behaviour)

How the feature will be exercised once built. Nothing here runs yet; the commands are the contract in `contracts/cli.md`.

## Automated acceptance

```bash
cd engine
uv run pytest tests/acceptance/test_briefing_almost_yours.py -q
```

It develops The Museum of Almosts from the 10 s fixture song with recorded model replies: starts a brief from title and song, checks measured facts are labelled, checks no prompt is produced before consent, allows it, runs a scripted discovery (one skipped question, one reply that claims a confirmed entry, one that repeats a covered topic, one that is malformed), sets the arc Longing, Hope, Connection, Loss, Acceptance, accepts one recommended boundary and rejects one, explores three directions, combines two, selects, approves, revises, and produces the Bible starter from confirmed entries only. It asserts the success criteria the engine can check (SC-002 to SC-005, SC-007 to SC-012). No model, image or video runs.

## By hand, CLI (stub backend, no model)

```bash
export MB_BACKEND=stub
P=$(mb project new --title "Almost Yours" --song engine/tests/fixtures/song10s.wav \
     --lyrics-file engine/tests/fixtures/lyrics.txt --json | jq -r .project)
mb analyze -p $P
mb brief start -p $P
mb brief sources -p $P                      # supplied, measured (with how), derived, not measured
mb brief set -p $P --section intention --text "Two people who almost chose each other"
mb brief set -p $P --section audience --aspect experience --text "A held breath, then acceptance"
mb brief emotion -p $P --file engine/tests/fixtures/briefing/arc.json
mb brief turn -p $P --text "It is about two people who almost chose each other"
mb brief prompt -p $P --kind discover       # refused: CONSENT_REQUIRED, lists what would be sent
mb assist -p $P --allow               # only on the creator's explicit yes
mb brief prompt -p $P --kind discover       # the prompt, its manifest, and the turn it answers
mb brief ingest -p $P --kind discover --reply-to 1 --file engine/tests/fixtures/briefing/reply-01.json
mb brief check -p $P                        # what is unconfirmed, what blocks approval
mb draft -p $P --mode two-lovers --look origami      # refused: the brief is not approved
mb brief approve -p $P
mb brief suggest -p $P --for field --section audience --aspect who   # a prompt only; writes nothing
mb brief suggest -p $P --for idea --draft "he keeps the light on"      # enhance an unsaved idea
mb brief suggest -p $P --for emotion --reply reply.json                # check a reply; still writes nothing
mb brief idea -p $P --text "he keeps the light on, until he does not" # the creator's save: project and brief together
mb brief show -p $P --markdown
mb art seed -p $P --from-brief --out /tmp/art-seed.json
```

## By hand, Studio

1. `mb studio start`, open `/new`, give a title and the song, create.
2. Choose **Creative Brief** (offered first; Template and Quick Start are beside it). The consent panel shows what is sent and what is never sent. Choose Allow for this project. Open "Show the complete prompt" once.
3. Answer two questions, skip one, say "leave the ending open".
4. Accept one proposal, edit one, reject one. Check the chips: Confirmed, Motionboard's reading, Suggested.
5. Open Sources: tempo and lines are measured; sections say not measured.
6. Explore concepts. Confirm nothing is selected and there is no draft button. Combine two, ask for a challenge.
7. Select a direction, approve the brief. Open the board: the storyboard step no longer waits.
8. Change the emotional peak: a revision opens; the approved version stays in force until approved; What changed lists it.
9. Reload at any step: the conversation and the brief are as left. Run `mb brief show` in a terminal: the same state.
10. Pause, then resume. Withdraw consent: the conversation and the brief stay and are editable by hand; no call is made. Allow again: discovery continues from the same message.
11. Export the project and import it: the consent panel appears again.
12. *(2026-11-29)* Beside Creative intention, click **AI suggest**: a suggestion appears, not saved. Regenerate it, edit it, **Add as mine**: it is a confirmed entry. In Boundaries, choose "avoid", type a draft and click **AI enhance**: the draft stays in the field until you choose **Replace my text in the field**.
13. In Project identity, click **Enhance idea**: your idea beside the enhanced one. **Keep original** changes nothing; **Use enhanced idea**, then **Save idea**, changes the project and the brief together (a revision if the brief was approved).
14. Click **AI suggest an arc**, then **Edit and use**: change a stage and **Save as mine**. Pause consent: every AI button is disabled with the reason.

## Compatibility check

```bash
mb project new --title "Quick" --song engine/tests/fixtures/song10s.wav --json
mb analyze -p <id> && mb draft -p <id> --mode two-lovers --look origami     # works: no brief, no gate
```

In the Studio, Template behaves as before. Quick Start gives the same three concepts with shots as before, after asking once for consent and showing what is sent. Neither creates a brief.

## Consent from chat

```bash
mb assist check -p $P                       # fails: CONSENT_REQUIRED, with what would be given
mb assist context -p $P --for director      # refused the same way
mb assist -p $P --allow --note "yes, use AI on this project"   # only on the creator's words; recorded as chat
mb assist context -p $P --for director      # text-only bundle; no media, recognisable paths filtered
mb assist -p $P --pause --note "hold off for now"
```

In a Claude chat, start any crew skill on a project without consent: it asks once. Say yes, then start another skill: it does not ask again. Open the Studio: it does not ask either.

## Security tests

```bash
cd studio
npx vitest run tests/unit/claude-runner.test.ts          # always: flags on every call, fail closed, no paths; no model
MB_LIVE_CLAUDE_TEST=1 npx vitest run tests/security      # live: one real Claude call; only with the owner's authorization
```

The live test plants a secret file, a command marker and a canary MCP server in an isolated folder and passes only if a restricted call touches none of them.

## Not verified by any of this

Whether the questions are good, whether the concepts are original, and whether the brief leads to a better film. Those are creative judgments for the creator and for a real production run.
