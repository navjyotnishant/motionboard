# Creative brief

Before anyone designs a world or draws a storyboard, a film needs to know what it is for, who it is for and what it must make them feel. The **creative brief** holds that. You can write it yourself, or talk it through with your own Claude, which asks one or two questions at a time and proposes entries you accept or reject. It is optional: a project without a brief works exactly as before.

## Two artifacts

| | What it is | Who writes it |
|---|---|---|
| Creative brief | intention, audience, emotional architecture, direction, metaphor, characters, boundaries, preferences, production limits, open questions, rationale | you, with proposals from Claude |
| Art Direction Bible | the film's world, materials, palette, light, camera, motifs, motion | the production designer, from the brief ([art-direction.md](art-direction.md)) |

The brief says what the film must do. The Bible says how it looks while doing it.

## Whose words are whose

Every entry carries where it came from, in words and not colour alone:

| Shown as | Means |
|---|---|
| **Confirmed by you** | you wrote it, or accepted it |
| **Motionboard's reading** | Claude's interpretation of what you said or of the lyrics, with its reasoning |
| **Suggested, not accepted** | a suggestion you have not answered |
| **Rejected** | you turned it down; it stays visible so it is not proposed again |

A model can only propose readings and suggestions. Writing "confirmed" in a reply changes nothing. Only your own action confirms, rejects or resolves an entry.

## Start, discuss, approve

```bash
mb brief start -p <id>                                   # a title and a song are enough
mb brief set -p <id> --section intention --text "what was almost said"
mb brief set -p <id> --section audience --text "a held breath that lets go" --aspect experience
mb brief set -p <id> --section boundaries --text "her face is never shown" --kind non_negotiable
mb brief emotion -p <id> --file arc.json                 # start, stages, resolution, aftertaste
mb brief confirm|reject|resolve|edit|remove -p <id> --entry <entry id>
mb brief check -p <id>                                   # what blocks approval, what is still open
mb brief submit -p <id>                                  # optional: awaiting your review
mb brief approve -p <id>                                 # after you say yes; or in the Studio
mb brief history|diff|show -p <id>
```

Approval needs two things only you can give: a confirmed **intention** and a confirmed **audience experience**. Everything else may stay open, and the approval says what is open.

After approval, any change opens a new draft version. The approved version stays in force until you approve the new one, and `mb brief diff` lists every difference between them.

In the Studio: **New project**, then **Start with a creative brief**. The workspace has the conversation on the left and the brief on the right, a **Concepts** tab, and **Sources**, which shows what was measured from the song and how. Song sections are not measured, so no section name or model time range ever appears on the measured loudness curve.

## Directions

From the brief, Claude explores at least three clearly different directions, each complete (approach, interpretation, emotional experience, structure, hook, metaphor, motifs, characters, places, key moments, visual language, complexity, risks, fit) and with no shots. A set that is one idea three times is reported as not distinct. It adds a Director's Recommendation with an argument on originality, emotional impact, storytelling and feasibility.

The recommendation is an argument, not a decision. Agreeing with it selects nothing. **Select this direction** is a separate action, yours alone:

```bash
mb concepts list -p <id>
mb concepts select -p <id> --concept <id>        # the same as mb concepts choose
mb concepts status -p <id> --concept <id> --to shortlisted|rejected --reason "too cold"
mb concepts recommendation -p <id> --set <id> --accept | --reject --reason "..."
```

You can combine two directions, ask for alternatives to one, or ask Claude to challenge the brief or a direction. A challenge is a review: it changes nothing.

## From brief to Bible and board

```bash
mb art seed -p <id> --from-brief --out seed.json   # a starter for the production designer
```

The starter is filled only from entries you confirmed, and every field says which entry it came from. It is not a Bible and `mb art draft` refuses it as one.

A Bible records the brief version it was built on. When you approve a newer brief, `mb art show` says so and names the changed sections. Nothing in the Bible or the board is changed or regenerated; you decide whether the designer revises it.

In a project that has a brief, the storyboard waits until a brief is approved. To go on without one, discard the draft brief (`mb brief discard`, or **Discard the draft brief** in the Studio).

## One consent, everywhere

Nothing from a project goes to a model until you allow it for that project. One answer covers the Studio, Quick Start, the command line and every crew skill in chat:

```bash
mb assist -p <id> --status
mb assist -p <id> --allow --note "<what you said>"    # from chat the note records your words
mb assist -p <id> --pause | --resume | --decline
```

**What is sent:** text and numbers only. Title, idea, format, lyrics, measured song facts (tempo, line times, loudest passages), your reference notes, the brief, and for crew skills the Bible and the board as text. **What is never sent:** audio, images, video or any other media file. No prompt or bundle reads one.

**What is filtered:** local paths are removed from the text wherever they can be recognised: the project folder, the song file and your home folder, wherever they appear; `file:` links; links to this Mac or your local network (`localhost`, `127.x`, `0.0.0.0`, `[::1]`, `*.local` such as `studio.local`), with or without `http://`; Windows drive and network paths (`C:\...`, `\\server\share`); home, current and parent folder paths (`~/...`, `./...`, `../...`); absolute Unix paths (`/Volumes/...`, `/opt/...`); and relative paths that end in a file name (`notes/draft.txt`). Web links (`https://...`, `navaan.online/...`) are kept.

**What the filter cannot catch:** it is a filter, not a guarantee. A bare file name (`lyrics-v2.txt`) or a relative folder with no file name (`plates/inbox`) reads like ordinary words and may be sent as written.

**What you must keep out:** text you write (lyrics, notes, ideas, brief entries) is sent as you wrote it. Motionboard never adds its own keys or session token to a call, but it does not look for passwords, API keys or tokens in what you type, so do not put them there.

The Studio can show the complete text of the next call before you make it.

Pausing stops calls and keeps everything. Declining withdraws consent and keeps everything; the brief stays fully editable by hand. A model's reply can never change consent. An imported project asks again.

## How the Studio calls Claude

The Studio calls the Claude command on your Mac, one call per request, counted against your Claude plan. Every call runs with no tools, no MCP servers, no slash commands, no saved session, safe mode and restricted settings:

```text
claude -p <prompt> --tools "" --strict-mcp-config --disable-slash-commands --no-session-persistence --safe-mode --restricted
```

It runs in an empty temporary folder that is removed afterwards, without the Studio's session token. If the command is missing, does not offer one of these options, or refuses one, no call is made and the Studio says why. There is no fallback to a call with fewer restrictions.

**The security test.** Assisted features stay off until a behavioural test has passed on your machine for your installed Claude version. It plants a secret file, a shell marker and an MCP server in a temporary folder, asks a restricted call to use all three, and checks that none was used, that no hook took part and that no plugin you installed loaded. Plugins built into the Claude command itself (`agents-md`, `telemetry`) cannot be turned off by any option that keeps your sign-in working, so they are allowed. It makes one real call to Claude, so it runs only when you start it:

```bash
cd studio
MB_LIVE_CLAUDE_TEST=1 npx vitest run --config vitest.live.config.ts
```

On a pass it writes `~/.motionboard/claude-restrictions.json`. A Claude update changes the version, so run it again after updating. Until then the Studio answers `CLAUDE_UNVERIFIED` and everything can still be written by hand.

## Crew skills are instructions

In chat, the crew skills carry the same consent step and get project material only through `mb assist context`, which refuses without consent. That is enforced by the engine. What a skill does with its own file tools in a chat session is guided by its instructions, not enforced: the skills say never to read project files directly and never to load media, and a conformance test checks that every crew skill says so. A chat model is still able to open a file if told to.

## Upgrading

`mb db migrate` applies migration 0005. It adds the brief, conversation, consent and concept-set tables, extends concepts and critiques, and links Bibles to briefs. No project gets a brief, and nothing new blocks a project without one. Existing concepts keep working. The Studio needs schema 5. Exports now carry briefs, conversation turns, concept sets and the Bible's brief version; consent is never exported.

Quick Start now asks for consent the first time on each project, and uses the same restricted call.
