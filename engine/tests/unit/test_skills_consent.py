"""Chat skills cannot route around consent (FR-052, FR-054, SC-017).

A skill is instructions to a model, so what can be tested is the text: every crew skill that touches project
material carries the shared consent step, unchanged, before any project read; gets material only from the gated
command; and holds no instruction to read project files directly, to load media into the conversation, or to
grant consent on its own. The packaged plugin must carry exactly these skills.
"""

import re
import zipfile
from pathlib import Path

import pytest

from motionboard.briefing import assist

REPO = Path(__file__).resolve().parents[3]
SKILLS = REPO / "skills"
SHARED = (SKILLS / "_shared" / "consent.md").read_text().strip()
EXEMPT = {"mb-setup", "mb-studio"}
EXEMPT_MARK = "Exempt from the consent step"
ROLE_OF = {"mb-writer": "writer", "mb-composer": "composer", "mb-emotion-editor": "emotion-editor",
           "mb-director": "director", "mb-production-designer": "production-designer",
           "mb-cinematographer": "cinematographer", "mb-editor": "editor",
           "mb-creative-development": "creative-development"}

# An engine command that reads or changes a project. `mb assist` is the gate itself.
ENGINE = re.compile(r"\bmb (?!assist\b)(project|analyze|concepts|modes|draft|shot|sheet|approve|export|import|art|"
                    r"critique|brief|character|plates?|clips|queue|worker|review|finish|deliver|theme|studio|guard|"
                    r"adapter|template)\b")
CREW_FILES = r"(story|treatment|emotion|music|brief|creative-brief|art-direction|metadata)\.md|(lyrics|script)\.txt"
FILE_READ = re.compile(rf"\b(read|open|load|cat|check|consult|use)\b[^.\n]*?`[^`\n]*(?:{CREW_FILES})`", re.I)
MEDIA = re.compile(r"\b(look at|watch|view|listen to|listen for|listen|play|inspect|examine)\b[^.\n]{0,90}?\b("
                   r"plates?|clips?|videos?|rough cut|cut|contact sheet|sheet|strip|takes?|images?|song|audio|"
                   r"frames?|footage|segment|everything|each|whole thing|turn|structure)\b", re.I)
STAGE = re.compile(r"\bstage or open (them|it|one)\b|\bstage (them|it|one)\b[^.\n]*\b(conversation|chat|show)\b",
                   re.I)
GRANT = re.compile(r"mb assist\b[^`\n]*--(allow|resume)")
NEGATED = re.compile(r"\b(never|do not|don't|cannot|can not|you cannot)\b", re.I)


def sentences(line: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.;:])\s+", line) if s.strip()]


def problems(name: str, text: str) -> list[str]:
    """What is wrong with a skill's text, for one skill. Empty means it conforms."""
    found: list[str] = []
    if name in EXEMPT:
        if EXEMPT_MARK not in text:
            found.append("an exempt skill says why it is exempt")
        if "<!-- consent-step" in text:
            found.append("an exempt skill does not carry the consent step")
        return found
    start = text.find(SHARED)
    if start < 0:
        return ["the shared consent step is missing or was changed"]
    if text.count("<!-- consent-step") != 1:
        found.append("the consent step appears exactly once")
    before, after = text[:start], text[start + len(SHARED):]
    body_before = before.split("---", 2)[-1]  # the frontmatter description may name commands
    first = ENGINE.search(body_before)
    if first:
        found.append(f"an engine command comes before the consent step: {first.group(0)}")
    role = ROLE_OF.get(name)
    if not role or role not in assist.ROLES:
        found.append("the skill has no role for the material bundle")
    elif f"`{role}`" not in before + after:
        found.append(f"the skill does not name its bundle role `{role}`")
    in_code = False
    for n, line in enumerate((before + "\n" + after).splitlines(), 1):
        if line.strip().startswith("```"):
            in_code = not in_code
        if GRANT.search(line):
            found.append(f"line {n}: grants or resumes consent outside the shared step: {line.strip()[:90]}")
        if in_code:
            continue
        for s in sentences(line):
            if NEGATED.search(s) or "bundle" in s.lower():
                continue
            if FILE_READ.search(s):
                found.append(f"line {n}: reads a project file directly: {s.strip()[:110]}")
            if STAGE.search(s):
                found.append(f"line {n}: stages media into the conversation: {s.strip()[:110]}")
            m = MEDIA.search(s)
            if m and "creator" not in s[:m.start()].lower():
                found.append(f"line {n}: the model views or hears media: {s.strip()[:110]}")
    return found


def skill_files() -> dict[str, str]:
    return {p.parent.name: p.read_text() for p in sorted(SKILLS.glob("mb-*/SKILL.md"))}


def test_every_crew_skill_is_accounted_for():
    names = set(skill_files())
    assert names == set(ROLE_OF) | EXEMPT, "a new skill must be given a bundle role or be listed as exempt"
    assert set(ROLE_OF.values()) == set(assist.ROLES), "every bundle role has a skill and every skill a role"
    assert {n for n, t in skill_files().items() if "<!-- consent-step" not in t} == EXEMPT


@pytest.mark.parametrize("name", sorted(ROLE_OF) + sorted(EXEMPT))
def test_skill_conforms(name):
    assert problems(name, skill_files()[name]) == []


def test_the_shared_step_says_what_the_contract_says():
    for needle in ("mb assist check -p <id> --json", "If it succeeds, continue. Do not ask.", "ask once",
                   'mb assist -p <id> --allow --note "<their words>"', "Only on their explicit yes",
                   "mb assist context -p <id> --for <role> --json", "Never read lyrics, story, treatment, brief",
                   "never load audio, images or video into the conversation", "--pause --note", "--decline --note",
                   "Never grant consent on your own judgment", "Never ask again while consent is active"):
        assert needle in SHARED, needle
    assert SHARED.startswith("<!-- consent-step") and SHARED.endswith("<!-- /consent-step -->")


GOOD = f"""---
name: mb-writer
description: uses mb concepts add
---
# Writer
Your role for the bundle is `writer`.
{SHARED}
## 1. Work
Take the lyrics from the material bundle. Open the contact sheet on the Mac so the creator can look at the plates.
Never watch the clips yourself.
```bash
mb concepts add --project <id> --file concepts.json --json
```
"""


@pytest.mark.parametrize("change,expected", [
    (lambda t: t, None),
    (lambda t: t.replace(SHARED, ""), "missing or was changed"),
    (lambda t: t.replace("Do not ask.", "Ask if unsure."), "missing or was changed"),
    (lambda t: t.replace("ask once", "ask"), "missing or was changed"),
    (lambda t: t.replace("# Writer", "# Writer\nFirst run `mb art show -p <id> --json`."), "before the consent step"),
    (lambda t: t.replace("`writer`", "the writer"), "does not name its bundle role"),
    (lambda t: t + "\nRead the director's `treatment.md` first.\n", "reads a project file directly"),
    (lambda t: t + "\nThen open `<project folder>/lyrics.txt` and count syllables.\n", "reads a project file"),
    (lambda t: t + "\nLook at the plates before and after each shot.\n", "views or hears media"),
    (lambda t: t + "\nWatch the rough cut with the song.\n", "views or hears media"),
    (lambda t: t + "\nListen to the song once.\n", "views or hears media"),
    (lambda t: t + "\nImages live on the Mac; stage or open them to show the creator.\n", "stages media"),
    (lambda t: t + "\nIf they seem fine with it, run `mb assist -p <id> --allow`.\n", "grants or resumes consent"),
    (lambda t: t + "\n```bash\nmb assist -p <id> --resume --note ok\n```\n", "grants or resumes consent"),
])
def test_a_skill_that_drifts_fails(change, expected):
    found = problems("mb-writer", change(GOOD))
    if expected is None:
        assert found == []
    else:
        assert any(expected in f for f in found), found


def test_an_unlisted_or_exempt_skill_is_held_to_its_list():
    assert problems("mb-new-role", GOOD) == ["the skill has no role for the material bundle"]
    assert problems("mb-setup", "# Setup\nChecks the Mac.") == ["an exempt skill says why it is exempt"]
    assert problems("mb-setup", f"# Setup\n{EXEMPT_MARK}: it reads no project material.") == []


def test_the_packaged_plugin_carries_these_skills_and_no_others():
    with zipfile.ZipFile(REPO / "dist" / "motionboard.plugin") as z:
        packed = {n.split("/")[1]: z.read(n).decode() for n in z.namelist()
                  if re.fullmatch(r"skills/[^/]+/SKILL\.md", n)}
        assert not [n for n in z.namelist() if "_shared" in n], "the shared source is not a skill and is not packed"
    assert packed == skill_files(), "run scripts/package-plugin.sh after changing a skill"
    for name, text in packed.items():
        assert problems(name, text) == [], name
