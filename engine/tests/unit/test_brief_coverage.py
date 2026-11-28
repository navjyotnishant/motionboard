"""Coverage: what the brief already holds per topic and boundary kind, computed, not guessed (research R6, FR-007,
FR-028, SC-002)."""

import pytest
from briefing_helpers import allow, conversation, exchange, mb, new_project

from motionboard.briefing import coverage


@pytest.fixture
def pid(mb_home, monkeypatch):
    monkeypatch.setenv("MB_BACKEND", "stub")
    p = new_project()
    assert mb("brief", "start", "-p", p)["ok"]
    allow(p)
    return p


def cov(pid):
    return mb("brief", "context", "-p", pid)["data"]


def test_an_empty_brief_is_all_askable_and_too_thin_for_concepts(pid):
    d = cov(pid)
    c = d["coverage"]
    assert c["askable"] == list(coverage.TOPICS) and c["skipped"] == []
    assert all(t == {"confirmed": 0, "inferred": 0, "open": 0, "skipped": False, "covered": False}
               for t in c["topics"].values())
    assert set(c["boundaries"]) == {"non_negotiable", "avoid", "strong_preference", "creative_freedom",
                                    "constraint", "risk"}
    assert d["ready_for_concepts"] is False and len(d["missing"]) == 2
    assert d["pending_turn"] is None and d["turns"] == [] and d["assist"]["active"] is True


def test_only_the_creators_confirmation_covers_a_topic(pid, tmp_path):
    steps = conversation()
    exchange(pid, tmp_path, steps[0])
    c = cov(pid)["coverage"]
    assert c["topics"]["intent"] == {"confirmed": 0, "inferred": 1, "open": 0, "skipped": False, "covered": False}
    assert "intent" in c["askable"], "a reading does not close a topic"
    mb("brief", "set", "-p", pid, "--section", "intention", "--text", "what was almost said")
    d = cov(pid)
    assert d["coverage"]["topics"]["intent"]["covered"] is True and "intent" not in d["coverage"]["askable"]
    assert d["ready_for_concepts"] is True and d["missing"] == [
        "the intended feeling (emotional architecture or audience experience)"]
    exchange(pid, tmp_path, steps[1])  # proposes the audience experience and an aftertaste, as readings
    d = cov(pid)
    assert d["missing"] == [] and d["coverage"]["topics"]["emotion"]["inferred"] == 1
    assert d["coverage"]["topics"]["audience"] == {"confirmed": 0, "inferred": 1, "open": 0, "skipped": False,
                                                   "covered": False}


def test_sections_map_to_topics_and_kinds_are_counted(pid):
    for section, text, extra in (("characters", "HER, alone", []), ("direction", "told backwards", []),
                                 ("metaphor", "paper boats", ["--aspect", "central"]),
                                 ("boundaries", "no rain", ["--kind", "avoid"]),
                                 ("boundaries", "her face is never shown", ["--kind", "non_negotiable"]),
                                 ("production", "one location", ["--kind", "constraint"]),
                                 ("rationale", "because the song never resolves", [])):
        assert mb("brief", "set", "-p", pid, "--section", section, "--text", text, *extra)["ok"]
    c = cov(pid)["coverage"]
    assert c["topics"]["story"]["confirmed"] == 2 and c["topics"]["visual"]["confirmed"] == 1
    assert c["askable"] == ["intent", "emotion", "audience"]
    assert {k: v["confirmed"] for k, v in c["boundaries"].items()} == {
        "non_negotiable": 1, "avoid": 1, "strong_preference": 0, "creative_freedom": 0, "constraint": 1, "risk": 0}
    rejected = mb("brief", "show", "-p", pid)["data"]["body"]["metaphor"][0]["id"]
    mb("brief", "reject", "-p", pid, "--entry", rejected)
    assert cov(pid)["coverage"]["topics"]["visual"]["covered"] is False, "a rejected entry covers nothing"
