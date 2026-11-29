# Studio contract: Creative Briefing

Local only, under the existing rules: session token, same-origin writes, all writes through whitelisted `mb` actions, argv validated with zod, no shell interpolation.

## Entry points

- `/new` (existing `StartFlow`): the first step asks only for title and song (or idea). Lyrics, idea, aspect and people stay available under "More". After create and analyse, **Creative Brief** is offered first, with **Template** and **Quick Start** as alternatives. Quick Start is the existing three-concept brainstorm under a clearer label. Both alternatives behave as today, and briefing is optional: choosing either creates no brief.
- `/p/:id/brief` (new): the Brief workspace. Reachable from the board header when the project has a brief.

## Read model (`GET /api/projects/:id`, extended)

- `brief`: `{approved, pending, versions, led: boolean, gate: string | null}`; versions carry `id, version, status, note, created_at, approved_at, approved_via`; `approved` and `pending` also `body` and `changes`.
- `assist`: `{state: not_asked | allowed | declined, paused, allowed_at}` for the project, and `pending_turn: seq | null` for the conversation.
- `turns`: the conversation, oldest first (`seq, speaker, kind, topic, text, questions, proposals, reply_to, surface, created_at`).
- `concepts`: gain `body, status, parents, set_id, origin, reject_reason`; `conceptSets`: `id, distinct_ok, notes, recommendation, recommendation_state`.
- `sources`: `supplied, measured, derived, not_measured` (from `mb brief sources`, cached per analysis).
- `artDirection.approved|pending`: gain `brief_version`, `brief_newer`.

The page reads these from the database on load and on change events, so reloading or returning later shows the same conversation, brief and pending turn.

## Routes

| Route | Does |
|---|---|
| `POST /api/brief/turn` `{project_id, message}` or `{project_id, retry: true}` | Stores the creator's turn (`mb brief turn`), then asks for a reply: `mb brief prompt --kind discover`, the local Claude command, `mb brief ingest --reply-to`. With `retry`, answers the pending turn again without storing a new one. |
| `POST /api/brief/concepts` `{project_id, force?, combine?: [ids], about?}` | Prompt, Claude, ingest for `concepts` or `combine`. |
| `POST /api/brief/challenge` `{project_id, about}` | Prompt, Claude, ingest for `challenge`. |
| `POST /api/brief/suggest` `{project_id, for: "field", section, kind?, aspect?, draft?}`, `{project_id, for: "idea", draft?}` or `{project_id, for: "emotion"}` | *(2026-11-29)* A preview: `mb brief suggest` (prompt, consent), one restricted Claude call, `mb brief suggest --reply` (consent again, shape check). Returns `{ok, suggestion, prompt}` (the exact text that was sent) and stores nothing. With `prompt_only: true` it returns only `{ok, prompt}`: the text a call would send, with no model call. No retry: an unusable answer is `502 BAD_ANSWER` and the creator regenerates. Other failures as the table below; a failure changes nothing. |
| `GET /api/assist/sends?project_id=&kind=` | The manifest of what a prompt of that kind contains (`mb assist --status`), for the consent panel. |
| `POST /api/brief/reference` (multipart) | Saves an image (png, jpg, webp; size limit as the song upload) to staging and calls `mb brief ref add`. The image stays on this Mac. |
| `POST /api/brainstorm` | Quick Start. Same request, same concepts and shot lists, same storage. It now follows the shared policy: `mb concepts prompt` (consent check and manifest), the restricted Claude call, then `mb concepts add` as today. Same response table as below. |

Responses of the four model routes (the three brief routes and Quick Start):

| Case | Status | State afterwards |
|---|---|---|
| Reply stored | 200 | turn and proposals stored |
| Consent not given, declined, or paused | 409 `CONSENT_REQUIRED` | a creator's turn, if any, is stored and pending; nothing was sent |
| Claude command missing | 424 `CLAUDE_MISSING` | the creator's turn is stored and pending |
| Tool restrictions cannot be enforced | 424 `CLAUDE_UNRESTRICTED` | the creator's turn is stored and pending; no call was made |
| Claude failed or timed out | 502 `CLAUDE_FAILED` | the creator's turn is stored and pending; nothing else changed |
| Reply not usable | 502 `BAD_ANSWER` | same; the route retries once before returning this |

The route never writes brief state itself. Only `mb brief turn` and `mb brief ingest` write, and `ingest` is one transaction, so a closed tab, a crash or a timeout between the steps leaves a pending turn and nothing partial.

The Claude call moves from the brainstorm route into `studio/src/lib/claude.ts` (find the command, run with a timeout, extract JSON) and all routes use it.

Every model route, the brief routes and Quick Start alike, runs it restricted (research R19, R23): `--tools ""`, `--strict-mcp-config` with no MCP configuration, `--disable-slash-commands`, `--no-session-persistence`, an empty temporary working folder, and the prompt as the only input. No file path is passed to it. Before the first brief call the helper reads the command's help and checks that every one of these flags exists. If one is missing, or the restricted run cannot start, it makes no call and the route returns `CLAUDE_UNRESTRICTED`; it never retries unrestricted. The Quick Start route uses the same helper and the same restrictions. The helper exports one way to call the model, the restricted one; no other Studio code starts the Claude command, and a test asserts it.

## Bridge actions (`POST /api/mb`), all argv-validated

`brief_start`, `assist` (`allow`, `decline`, `pause`, `resume`), `brief_set`, `brief_edit`, `brief_confirm`, `brief_reject`, `brief_resolve`, `brief_remove`, `brief_emotion`, `brief_submit`, `brief_send_back`, `brief_approve`, `brief_discard`, `brief_ref_remove`, `concept_status`, `concept_select`, `concept_recommendation`, `art_seed`.

*(2026-11-29)* `brief_idea` (`mb brief idea`, with `if_updated_at`): saving the idea is the creator's act; a suggestion is never saved by the route that made it.

## Consent before the first assisted call

One consent panel, one manifest component and one invocation path serve Creative Discovery and Quick Start. Consent given in either covers the project, and it is the same state the chat skills and the command line use (research R24): consent given in chat means the Studio does not ask, and pausing in the Studio stops the skills.

Before any call to Claude for a project, from the Brief workspace or from Quick Start on the start screen, the Studio shows a consent panel. It is not a notice that can be missed: the message box, Explore concepts and Challenge are disabled until the creator answers.

The panel states:

- Discovery uses the creator's own Claude on this Mac, one call per message, and counts against their Claude plan.
- **What is sent**, from the manifest for that kind of call: title, idea, format and audience; the lyrics text; measured song numbers; for the brief, the brief so far, recent messages and reference notes and links; for Quick Start, the answers typed into its form and the names of modes and looks.
- **What is never sent**: the song file or any audio; reference images or any media; file paths; keys.
- Two choices: **Allow for this project** and **Not now, I will write the brief myself**.

After that:

- The manifest stays visible by default in the conversation header (a compact "What is sent" summary that opens the full list). "Show the complete prompt" opens the exact text of the next call; inspecting it is optional and never blocks sending.
- **Pause** stops assisted calls; **Resume** continues. **Stop using Claude for this project** withdraws consent. Both keep the conversation, the brief, the concepts and the references, and the brief stays editable by hand.
- A project imported from an export shows the consent panel again, whatever was allowed where it came from.
- Declining at the start leaves the workspace fully usable by hand. The choice can be changed later from the same header.

## UI

Brief workspace, dark and imagery first like the rest of the Studio. Three areas:

- **Conversation** (left): the transcript, a message box, Skip (per question), and "Leave this open". Proposals from a reply appear under it as cards with Accept, Edit and Reject. A pending turn shows "No reply yet" with **Try again**; an error shows what failed and the same button.
- **Brief** (right): the twelve sections. Every entry shows a provenance chip with distinct wording and colour, never colour alone: **Confirmed by you**, **Motionboard's reading** (reasoning and confidence shown), **Suggested, not accepted** (rationale shown), **Rejected** (collapsed). Accepting a proposal is always a click by the creator on that entry; there is no "accept all". Entries are editable in place. Outstanding questions are a visible section with a count in the header, and each shows the question it came from and Resolve.
- **Sources** (drawer): supplied material, measured facts with how each was measured, derived values, what was not measured, references. It never shows an interpretation.

Emotional architecture: a horizontal strip of stages over the measured loudness curve, peak marked. The curve is labelled "measured loudness". Stage boundaries carry their own provenance chip. Song sections are not measured. A stage boundary, time range or section name that came from a model (a "chorus", "the bridge") is shown as Motionboard's reading, with its chip, in the stage row only. The loudness curve carries no section markers, labels or boundaries of any kind, and the sources drawer says "sections are not measured".

Concepts tab: cards for at least three directions with every part, status controls (shortlist, reject), **Select this direction** as a separate control, Combine (pick two), Ask for alternatives, Challenge this. The Director's Recommendation is a panel with its four arguments and the buttons "I agree" and "I disagree"; neither selects a concept, and the recommended card carries a "Recommended" label only. Combined concepts show their parents. There is no "draft the board" button here.

Header: status (Draft, Awaiting your review, Approved vN), Submit, Approve, Send back, What changed, and, when a Bible exists, which brief version it was built on and whether a newer brief is approved. Approve lists what is still unconfirmed and open before the creator confirms.

Board gate bar: in a project with a brief and no approved version, the storyboard step shows "waits for the creative brief" with a link to the workspace and "Discard the draft brief" as the way back to the quick path. In that state the start screen's Template and Quick Start show the same message instead of drafting.

Suggestions in the brief *(2026-11-29)*: beside each supported field's add row, **AI suggest** (or **AI enhance** when the creator has typed something) asks for one suggestion with the selected kind or aspect. It appears below the row as "Claude's suggestion, not saved", editable, with **Add as mine**, **Put it in the field** (or **Replace my text in the field**), **Regenerate** and **Discard**. The idea in Project identity has **Edit** and **Enhance idea** (**Suggest an idea** when empty); the result shows the original beside the editable proposal with **Use enhanced idea**, **Keep original** and **Regenerate**, and only **Save idea** stores it. The emotional architecture has **AI suggest an arc**; the proposal lists the stages, the peak, the resolution and the aftertaste, labels any time as a reading, and **Edit and use** loads it into the arc editor, where only **Save as mine** stores it. Each suggestion shows "The exact prompt that was sent". Before sending, the consent bar's prompt viewer has a choice of prompt: the conversation's, the idea's, the arc's, or one field's (`prompt_only`, no call). **Add as mine** and a suggested arc's **Save as mine** are checked against the brief as it was when the suggestion was asked for: if it changed, nothing is saved and the box says so, with **Add it anyway** / **Save it anyway**. While a request runs the button reads "Asking Claude…"; a failure shows its reason and that the creator's text is unchanged. Every action is disabled, with the reason, while consent is not active or Claude is unavailable.

Without the Claude command, or when its tool restrictions cannot be enforced: the conversation box is disabled with the reason; the brief remains fully editable by hand.

## Not in this feature

The Projects dashboard is unchanged. Brief state on project cards is the follow-up.


## As built (Phase 7)

Differences from the text above, all on the side of refusing more:

- **Restrictions.** Every call is `claude -p <prompt> --tools "" --strict-mcp-config --disable-slash-commands --no-session-persistence --safe-mode --restricted`, in an empty temporary folder that is removed afterwards, with the Studio session token taken out of the environment. `--safe-mode` and `--restricted` were added after the live probe showed user-level hooks still firing with the first four flags. Their effect is not yet verified: that is what the live test asserts.
- **A fourth refusal, `CLAUDE_UNVERIFIED` (424).** The helper makes no call unless `MB_HOME/claude-restrictions.json` names the installed command's version and exactly the restrictions above. Only the opt-in live test (`studio/tests/security/claude-restrictions.live.test.ts`, run with `MB_LIVE_CLAUDE_TEST=1 npx vitest run --config vitest.live.config.ts`) writes that record, and only when every check passed. A Claude update changes the version, so the test must pass again before assisted features return. Writing by hand never depends on it.
- **A refused flag at call time** ("unknown option" from the command) is `CLAUDE_UNRESTRICTED`, with one attempt and no second, weaker one.
- **One pipeline.** `studio/src/lib/assisted.ts` runs prompt (`mb brief prompt` or `mb concepts prompt`, which check consent), the restricted call, then ingest (`mb brief ingest`). The Quick Start route uses the same helper and saves with `mb concepts add` as before. `studio/src/lib/prompts/` is gone. Only `lib/claude.ts`, `lib/mb.ts` and `lib/memory.ts` may start a process, and only `claude.ts` knows the command; `tests/unit/claude-runner.test.ts` fails if that changes.
- **Consent** is read from `project_assist` and written only through the `assist` bridge action (`mb assist --allow|--decline|--pause|--resume`, actor studio). The Studio stores no consent of its own.
- **Skipping a question** is a bridge action, `brief_skip` (`mb brief turn --skip|--leave-open --question N`), not a route: it makes no model call.
- **Sources** come from the measured snapshot stored in the brief (`identity.measured`) and the analysis loudness, thinned to 240 points for the curve.
- **The start screen** shows no separate gate message: `mb draft` refuses with `GATE_NOT_APPROVED` when a project has a brief and none approved, and the board's gate bar explains it with a link and "Discard the draft brief".
- **Browser tests** use a stand-in command, `studio/tests/e2e/claude-stub.cjs` (the task list says `.sh`), with a verification record for the stand-in written into the throwaway `MB_HOME` by `serve.sh`.
- **Not covered by a browser test:** combine and alternatives, the arc editor, references, submit and send back. The engine tests cover their rules; the controls exist.
