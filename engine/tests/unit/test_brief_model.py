"""The brief body: the two write paths, approval requirements, changes between versions, the readable view
(FR-012, FR-013, FR-014, FR-017, FR-018)."""

import json
from pathlib import Path

import pytest

from motionboard.briefing import model
from motionboard.report import MbError

REPO = Path(__file__).resolve().parents[3]


def test_engine_schema_is_the_spec_contract():
    spec = json.loads((REPO / "specs/004-creative-briefing/contracts/creative-brief.schema.json").read_text())
    assert model.schema() == spec
    assert tuple(spec["properties"]) == model.SECTIONS and len(model.SECTIONS) == 12


def body_with(*adds):
    b = model.empty_body()
    return b, [model.add(b, *a[:2], "chat", **(a[2] if len(a) > 2 else {})) for a in adds]


def test_creator_entries_are_confirmed_and_valid():
    b, (i, a, n) = body_with(("intention", "let go without bitterness"),
                             ("audience", "a quiet ache, then relief", {"aspect": "experience"}),
                             ("boundaries", "no rain", {"kind": "avoid"}))
    assert {e["provenance"] for e in (i, a, n)} == {"confirmed"} and i["via"] == "chat"
    assert model.validate(b) == [] and model.approval_errors(b) == []
    assert [s for s, _ in model.iter_entries(b)] == ["intention", "audience", "boundaries"]


def test_kinds_and_aspects_belong_to_their_sections():
    b = model.empty_body()
    with pytest.raises(MbError, match="needs --kind"):
        model.add(b, "boundaries", "no rain", "chat")
    with pytest.raises(MbError, match="does not belong"):
        model.add(b, "boundaries", "handheld only", "chat", kind="constraint")
    with pytest.raises(MbError, match="does not belong"):
        model.add(b, "intention", "x", "chat", aspect="experience")
    with pytest.raises(MbError, match="entries are added to"):
        model.add(b, "identity", "x", "chat")
    assert model.validate(b) == []


def test_model_path_never_writes_confirmed_or_rejected():
    b = model.empty_body()
    res = model.model_write(b, [
        {"section": "intention", "text": "a film about restraint", "provenance": "confirmed", "reasoning": "the idea"},
        {"section": "intention", "text": "decided", "provenance": "rejected", "reasoning": "r"},
        {"section": "metaphor", "text": "the unsent letter", "provenance": "recommended", "reasoning": "line 3",
         "aspect": "central", "confidence": "high"},
        {"section": "audience", "text": "late night listeners", "provenance": "inferred", "reasoning": "tempo",
         "confidence": "low", "aspect": "who"},
    ], turn=4)
    assert [s["provenance"] for s in res["stored"]] == ["inferred", "inferred", "recommended", "inferred"]
    assert [d["claimed"] for d in res["downgraded"]] == ["confirmed", "rejected"]
    assert all(e["provenance"] in model.MODEL_PROVENANCE and e["turn"] == 4 for _, e in model.iter_entries(b))
    assert "confidence" not in b["metaphor"][0] and b["audience"][0]["confidence"] == "low"
    assert model.validate(b) == []
    assert model.approval_errors(b), "a brief made only of readings cannot be approved"


def test_model_path_refusals():
    b = model.empty_body()
    res = model.model_write(b, [
        {"section": "intention", "text": "no reason given", "provenance": "inferred"},
        {"section": "identity", "text": "a new title", "provenance": "inferred", "reasoning": "r"},
        {"section": "boundaries", "text": "no faces", "provenance": "recommended", "reasoning": "r"},
        {"section": "boundaries", "text": "no faces", "provenance": "recommended", "reasoning": "r", "kind": "risk"},
        {"section": "nowhere", "text": "x", "reasoning": "r"},
        "not an object",
        {"section": "intention", "text": "  ", "reasoning": "r"},
    ])
    assert res["stored"] == [] and len(res["refused"]) == 7
    assert [e for _, e in model.iter_entries(b)] == []
    assert "reasoning" in res["refused"][0]["reason"] and "cannot write" in res["refused"][1]["reason"]


def test_model_path_never_changes_a_settled_entry():
    b, (kept, gone) = body_with(("intention", "hold the silence"), ("intention", "make it loud"))
    model.reject(b, gone["id"], "chat", "wrong film")
    frozen = json.dumps([kept, gone], sort_keys=True)
    res = model.model_write(b, [
        {"section": "intention", "text": "actually, make it loud", "provenance": "inferred", "reasoning": "chorus",
         "confidence": "high", "about": kept["id"]},
        {"section": "intention", "text": "loud after all", "provenance": "inferred", "reasoning": "r",
         "about": gone["id"]},
    ])
    assert json.dumps(b["intention"][:2], sort_keys=True) == frozen
    assert [(s["provenance"]) for s in res["stored"]] == ["recommended", "recommended"]
    assert b["intention"][2]["about"] == kept["id"] and "confidence" not in b["intention"][2]


def test_model_flags_open_questions_but_cannot_resolve_one():
    b = model.empty_body()
    model.model_write(b, [{"section": "open_questions", "text": "does HE appear?", "provenance": "inferred",
                           "reasoning": "two voices", "resolved": True, "resolved_by": "E1"}])
    q = b["open_questions"][0]
    assert q["provenance"] == "recommended" and "resolved" not in q and "resolved_by" not in q
    assert [x["id"] for x in model.open_questions(b)] == [q["id"]]
    model.resolve(b, q["id"], "studio")
    assert model.open_questions(b) == [] and b["open_questions"][0]["resolved"] is True


def test_confirm_reject_edit_follow_the_creator():
    b = model.empty_body()
    model.model_write(b, [{"section": "preferences", "text": "long takes", "provenance": "recommended",
                           "reasoning": "slow tempo", "kind": "strong_preference"},
                          {"section": "characters", "text": "HER, alone", "provenance": "inferred", "reasoning": "r",
                           "confidence": "medium"}])
    pref, char = b["preferences"][0], b["characters"][0]
    section, e = model.confirm(b, pref["id"], "studio", kind="non_negotiable")
    assert section == "boundaries" and b["preferences"] == [] and b["boundaries"] == [e]
    assert (e["provenance"], e["kind"], e["via"]) == ("confirmed", "non_negotiable", "studio")
    _, c = model.edit(b, char["id"], "HER, and an empty chair", "chat")
    assert c["provenance"] == "confirmed" and "reasoning" not in c and "confidence" not in c
    _, r = model.reject(b, char["id"], "chat", "no people at all")
    assert r["provenance"] == "rejected" and r["reject_reason"] == "no people at all"
    with pytest.raises(MbError, match="only an open question"):
        model.resolve(b, char["id"], "chat")
    with pytest.raises(MbError, match="--kind applies"):
        model.confirm(b, char["id"], "chat", kind="avoid")
    model.remove(b, char["id"])
    assert b["characters"] == [] and model.validate(b) == []


def test_approval_needs_the_creators_intention_and_intended_experience():
    b = model.empty_body()
    assert len(model.approval_errors(b)) == 2
    model.model_write(b, [{"section": "intention", "text": "t", "provenance": "inferred", "reasoning": "r"},
                          {"section": "audience", "text": "t", "provenance": "inferred", "reasoning": "r",
                           "aspect": "experience"}])
    assert len(model.approval_errors(b)) == 2, "readings do not count"
    i = model.add(b, "intention", "mine", "chat")
    model.add(b, "audience", "night owls", "chat", aspect="who")
    assert len(model.approval_errors(b)) == 1, "an audience entry that is not the experience does not count"
    x = model.add(b, "audience", "held breath", "chat", aspect="experience")
    assert model.approval_errors(b) == []
    model.reject(b, x["id"], "chat")
    assert len(model.approval_errors(b)) == 1, "a rejected entry does not count"
    model.confirm(b, x["id"], "chat")
    model.reject(b, i["id"], "chat")
    assert model.approval_errors(b) == [model.approval_errors(model.empty_body())[0]]
    assert len(model.unconfirmed(b)) == 2  # every other section may stay open


def test_emotion_proposals_keep_settled_slots_and_one_peak():
    b = model.empty_body()
    stage = lambda **k: {"section": "emotion", "text": k.get("label", "x"), "provenance": "inferred",  # noqa: E731
                         "reasoning": "the lift at the chorus", "stage": k}
    model.model_write(b, [stage(slot="start", label="longing"), stage(slot="stage", label="ache", order=1, peak=True,
                                                                     **{"from": 12, "to": 20.5}),
                          stage(slot="stage", label="release", order=2, peak=True),
                          stage(slot="resolution", label="acceptance", resolution="open")])
    em = b["emotion"]
    assert em["start"]["text"] == "longing" and em["resolution"]["type"] == "open"
    assert [(s["label"], s.get("peak", False)) for s in em["stages"]] == [("ache", True), ("release", False)]
    assert em["stages"][0]["from"] == 12.0 and em["stages"][0]["provenance"] == "inferred"
    assert model.validate(b) == []
    model.confirm(b, em["start"]["id"], "chat")
    res = model.model_write(b, [stage(slot="start", label="anger")])
    assert em["start"]["text"] == "longing" and em["start"]["provenance"] == "confirmed"
    assert res["stored"][0]["provenance"] == "recommended" and b["rationale"][0]["about"] == em["start"]["id"]
    em["stages"][1]["peak"] = True
    assert any("at most one" in e for e in model.validate(b))


def test_diff_accounts_for_every_difference():
    old, (a, b_, c) = body_with(("intention", "first"), ("metaphor", "a door", {"aspect": "central"}),
                                ("preferences", "slow", {"kind": "strong_preference"}))
    old["identity"] = {"title": "Almost", "format": {"aspect": "9:16"}}
    new = model.clone(old)
    assert model.diff(old, new)["counts"] == {"added": 0, "removed": 0, "changed": 0, "fields": 0}
    model.edit(new, a["id"], "second", "studio")
    model.remove(new, b_["id"])
    model.confirm(new, c["id"], "chat", kind="avoid")
    added = model.add(new, "rationale", "because", "chat", about=a["id"])
    new["identity"]["format"]["aspect"] = "16:9"
    new["direction"].update(concept_id="C1", approach="mood piece")
    d = model.diff(old, new)
    assert d["counts"] == {"added": 1, "removed": 1, "changed": 2, "fields": 3}
    assert d["added"]["rationale"][0]["id"] == added["id"] and d["removed"]["metaphor"][0]["id"] == b_["id"]
    assert d["changed"]["intention"][0]["fields"]["text"] == {"from": "first", "to": "second"}
    moved = d["changed"]["boundaries"][0]["fields"]
    assert moved["section"] == {"from": "preferences", "to": "boundaries"} and moved["kind"]["to"] == "avoid"
    assert {f["path"] for f in d["fields"]} == {"identity.format.aspect", "direction.concept_id", "direction.approach"}
    prov = model.clone(new)
    model.reject(prov, a["id"], "chat")
    assert model.diff(new, prov)["changed"]["intention"][0]["fields"]["provenance"] == {
        "from": "confirmed", "to": "rejected"}
    assert model.diff(None, old)["counts"]["added"] == 3


def test_markdown_groups_entries_by_where_they_came_from():
    b, _ = body_with(("intention", "hold the silence"))
    model.model_write(b, [{"section": "intention", "text": "a study of restraint", "provenance": "inferred",
                           "reasoning": "sparse arrangement", "confidence": "medium"},
                          {"section": "intention", "text": "end on the door", "provenance": "recommended",
                           "reasoning": "it closes the image"}])
    gone = model.add(b, "intention", "make it loud", "chat")
    model.reject(b, gone["id"], "chat", "wrong film")
    md = model.render_markdown(b, {"title": "Almost Yours", "version": 2, "status": "draft"})
    section = md.split("## 2. Creative intention")[1].split("## 3.")[0]
    order = [section.index(model.LABELS[p]) for p in model.PROVENANCE]
    assert order == sorted(order)
    confirmed = section.split(model.LABELS["inferred"])[0]
    assert "hold the silence" in confirmed and "restraint" not in confirmed and "door" not in confirmed
    assert "Why: sparse arrangement Confidence: medium." in section and "Reason: wrong film" in section
    assert md.count("## ") == 12 and "Editing this file changes nothing" in md
