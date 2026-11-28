"""Emotional architecture, boundaries, concept exploration and refinement (US4 to US7; SC-005). Replies are
recorded; no model is called."""

import json

import pytest
from briefing_helpers import BRIEFING, allow, mb, new_project, reply_file, snapshot

from motionboard.briefing import concepts as concepts_mod
from motionboard.db.connection import connect


def direction(title, approach="metaphorical story", metaphor="paper boats as unsent words", **over):
    c = {"title": title, "premise": f"{title}: she keeps what she never sent.", "approach": approach,
         "interpretation": "the song is about restraint, not loss", "emotional_experience": "a held breath released",
         "narrative_structure": "one night, told forward", "visual_hook": "a river of folded letters",
         "central_metaphor": metaphor, "motifs": ["a thread", "wet paper"], "characters": "HER, and an absence",
         "environments": "a riverbank at night", "key_moments": ["the first boat", "the thread snaps"],
         "visual_language": "paper, low light, slow drift", "complexity": "medium",
         "risks": ["paper figures may flicker"], "fit": "it shows the almost without explaining it"}
    return {**c, **over}


def three(**rec):
    return {"concepts": [direction("Unsent"), direction("The Empty Stage", "performance", "a stage with no audience"),
                         direction("Tide Table", "mood piece", "the sea keeping time")],
            "recommendation": {"concept": 0, "summary": "Unsent says the most with the least.",
                               "criteria": {"originality": "the letters are the lyric made physical",
                                            "emotional_impact": "release lands on the last boat",
                                            "storytelling": "one clear turn", "feasibility": "one location"}, **rec}}


@pytest.fixture
def pid(mb_home, monkeypatch):
    monkeypatch.setenv("MB_BACKEND", "stub")
    p = new_project()
    assert mb("analyze", "-p", p)["ok"]
    assert mb("brief", "start", "-p", p)["ok"]
    allow(p)
    return p


def confirmed(pid):
    mb("brief", "set", "-p", pid, "--section", "intention", "--text", "what was almost said")
    mb("brief", "set", "-p", pid, "--section", "audience", "--text", "an exhale", "--aspect", "experience")


def explore(pid, tmp_path, reply, *extra):
    return mb("brief", "ingest", "-p", pid, "--kind", "concepts", "--file", reply_file(tmp_path, reply), *extra)


# --- emotional architecture (US4) ------------------------------------------------------------------------------

def test_the_longing_to_acceptance_arc_is_stored_as_the_creators(pid):
    out = mb("brief", "emotion", "-p", pid, "--file", BRIEFING / "arc.json")
    assert out["ok"], out
    em = out["data"]["emotion"]
    assert em["start"]["text"] == "longing" and em["aftertaste"]["text"] == "a quiet relief"
    assert [(s["label"], s["order"], s.get("peak", False)) for s in em["stages"]] == [
        ("longing", 1, False), ("ache", 2, True), ("acceptance", 3, False)]
    assert em["resolution"]["type"] == "resolved" and em["resolution"]["entry"]["text"] == "she lets go"
    every = [em["start"], em["aftertaste"], em["resolution"]["entry"], *em["stages"]]
    assert {e["provenance"] for e in every} == {"confirmed"} and out["data"]["single_mood"] is False
    assert mb("brief", "check", "-p", pid)["data"]["open_questions"] == []
    view = mb("brief", "show", "-p", pid)["data"]["emotion_view"]
    assert [s["time_range"] for s in view["stages"]] == ["set by the creator"] * 3
    assert view["measured"]["label"] == "measured" and view["measured"]["loudest_passages"]
    assert "peak" not in json.dumps(view["measured"]) and "ache" not in json.dumps(view["measured"])
    assert any("sections" in x for x in view["not_measured"])
    assert any("not measured from the song" in x for x in out["not_verified"])


def test_one_mood_is_a_start_not_an_architecture(pid, tmp_path):
    for arc in ({"start": "melancholy"}, {"stages": [{"label": "melancholy"}]}):
        out = mb("brief", "emotion", "-p", pid, "--file", reply_file(tmp_path, arc))
        assert out["ok"] and out["data"]["single_mood"] is True
        em = out["data"]["emotion"]
        assert set(em) == {"start"} and em["start"]["text"] == "melancholy"
        assert any("not an emotional architecture" in x for x in out["not_verified"])
    qs = mb("brief", "check", "-p", pid)["data"]["open_questions"]
    assert qs and all("one mood, not yet an arc" in q["text"] and q["provenance"] == "recommended" for q in qs)


@pytest.mark.parametrize("arc,why", [
    ({"start": "a", "stages": [{"label": "x", "peak": True}, {"label": "y", "peak": True}]}, "one peak"),
    ({"stages": [{"label": "x"}, {"change": "no label"}]}, "needs a label"),
    ({"start": "a", "resolution": {"type": "happy"}}, "resolution type"),
    ({"start": "a", "stages": [{"label": "x", "from": 5, "to": 2}, {"label": "y"}]}, "after from"),
    ({"start": "a", "mood": "blue"}, "unknown part"), ({}, "nothing to store")])
def test_an_invalid_arc_stores_nothing(pid, tmp_path, arc, why):
    before = snapshot(pid)
    out = mb("brief", "emotion", "-p", pid, "--file", reply_file(tmp_path, arc))
    assert out["error"]["code"] == "INVALID_INPUT" and why in out["error"]["message"], out["error"]
    assert snapshot(pid) == before


# --- boundaries (US5) ------------------------------------------------------------------------------------------

def test_boundaries_sort_into_kinds_and_recommendations_need_a_reason(pid, tmp_path):
    made = {}
    for section, kind, text in (("boundaries", "non_negotiable", "her face is never shown"),
                                ("boundaries", "avoid", "no rain"),
                                ("preferences", "strong_preference", "long takes"),
                                ("preferences", "creative_freedom", "the colour of the water"),
                                ("production", "constraint", "one location"), ("production", "risk", "paper flicker")):
        made[kind] = mb("brief", "set", "-p", pid, "--section", section, "--text", text, "--kind", kind)["data"]
        assert made[kind]["section"] == section and made[kind]["entry"]["kind"] == kind
    mb("brief", "turn", "-p", pid, "--text", "What would you rule out?", "--topic", "boundaries")
    reply = {"reply": "Two suggestions.", "questions": [], "proposals": [
        {"section": "boundaries", "kind": "avoid", "text": "No slow-motion tears", "provenance": "recommended",
         "reasoning": "it tells the audience what to feel"},
        {"section": "boundaries", "kind": "avoid", "text": "No lyrics on screen", "provenance": "recommended",
         "reasoning": "the film should not caption itself"},
        {"section": "boundaries", "kind": "non_negotiable", "text": "Always night", "provenance": "recommended"}]}
    out = mb("brief", "ingest", "-p", pid, "--kind", "discover", "--file", reply_file(tmp_path, reply))
    assert [s["text"] for s in out["data"]["stored"]] == ["No slow-motion tears", "No lyrics on screen"]
    assert "no reasoning" in out["data"]["refused"][0]["reason"]
    tears, lyrics = (s["id"] for s in out["data"]["stored"])
    kept = mb("brief", "confirm", "-p", pid, "--entry", tears, "--kind", "strong_preference")["data"]
    assert kept["section"] == "preferences" and kept["entry"]["provenance"] == "confirmed"
    assert mb("brief", "reject", "-p", pid, "--entry", lyrics, "--reason", "I want one line on screen")["ok"]
    cov = mb("brief", "context", "-p", pid)["data"]["coverage"]["boundaries"]
    assert {k: v["confirmed"] for k, v in cov.items()} == {
        "non_negotiable": 1, "avoid": 1, "strong_preference": 2, "creative_freedom": 1, "constraint": 1, "risk": 1}


# --- exploration (US6) -----------------------------------------------------------------------------------------

def test_thin_discovery_is_said_before_exploring(pid):
    thin = mb("brief", "prompt", "-p", pid, "--kind", "concepts")
    assert thin["error"]["code"] == "INVALID_INPUT" and thin["data"]["thin"] is True
    assert len(thin["data"]["missing"]) == 2
    forced = mb("brief", "prompt", "-p", pid, "--kind", "concepts", "--force")
    assert forced["ok"] and forced["data"]["forced"] is True and any("thin" in x for x in forced["not_verified"])
    confirmed(pid)
    ok = mb("brief", "prompt", "-p", pid, "--kind", "concepts")
    assert ok["ok"] and ok["data"]["forced"] is False and "shots" not in json.dumps(ok["data"]["reply_shape"])
    assert "Do not write shots" in ok["data"]["prompt"] and "what was almost said" in ok["data"]["prompt"]


def test_three_complete_directions_no_shots_and_nothing_selected(pid, tmp_path):
    confirmed(pid)
    reply = three()
    reply["concepts"][0]["shots"] = [{"visual": "a boat", "action": "it drifts"}]
    reply["concepts"][1]["status"] = "selected"
    reply["concepts"][1]["chosen"] = True
    out = explore(pid, tmp_path, reply)
    assert out["ok"], out
    got = out["data"]["concepts"]
    assert [c["title"] for c in got] == ["Unsent", "The Empty Stage", "Tide Table"]
    assert all(c["status"] == "explored" and c["chosen"] is False and c["origin"] == "brief" and c["sample_shots"] == []
               and not concepts_mod.missing_parts({"premise": c["premise"], **c["body"]}) for c in got)
    s = out["data"]["set"]
    assert s["distinct_ok"] is True and s["forced"] is False and s["recommendation_state"] == "proposed"
    assert s["recommendation"]["concept_id"] == got[0]["id"] and set(s["recommendation"]["criteria"]) == set(
        concepts_mod.CRITERIA)
    assert any("shot lists in the reply were dropped" in n for n in s["notes"])
    assert concepts_mod.NOT_VERIFIED in out["not_verified"]
    conn = connect()
    assert conn.execute("SELECT count(*) FROM shot WHERE project_id = ?", (pid,)).fetchone()[0] == 0
    assert conn.execute("SELECT concept_id FROM project WHERE id = ?", (pid,)).fetchone()[0] is None
    conn.close()
    assert "concept_id" not in mb("brief", "show", "-p", pid)["data"]["body"]["direction"]
    # agreeing with the recommendation selects nothing either
    agreed = mb("concepts", "recommendation", "-p", pid, "--set", s["id"], "--accept")
    assert agreed["data"]["set"]["recommendation_state"] == "accepted"
    assert all(c["status"] == "explored" for c in mb("concepts", "list", "-p", pid)["data"]["concepts"])
    assert "concept_id" not in mb("brief", "show", "-p", pid)["data"]["body"]["direction"]
    assert mb("concepts", "recommendation", "-p", pid, "--set", s["id"])["error"]["code"] == "INVALID_INPUT"


def test_a_set_that_is_one_idea_three_times_is_reported(pid, tmp_path):
    confirmed(pid)
    same = {"concepts": [direction("By the River"),
                         direction("By the Sea", metaphor="Paper boats, as the unsent words"),
                         direction("By the Lake", metaphor="unsent words as paper boats")]}
    out = explore(pid, tmp_path, same)
    assert out["ok"] and out["data"]["set"]["distinct_ok"] is False
    assert any("not meaningfully different" in n for n in out["not_verified"])
    assert any("no Director's Recommendation" in n for n in out["data"]["set"]["notes"])


def test_an_incomplete_direction_is_named_and_too_few_are_refused(pid, tmp_path):
    confirmed(pid)
    reply = three(concept=7)
    reply["concepts"][2] = direction("Tide Table", "vibes", "the sea keeping time", risks=[], fit="")
    out = explore(pid, tmp_path, reply)
    notes = out["data"]["set"]["notes"]
    assert any(n.startswith('incomplete: "Tide Table" is missing') and "risks" in n and "fit" in n and "approach" in n
               for n in notes)
    assert out["data"]["set"]["recommendation"] == {} and any("named no direction" in n for n in notes)
    before = snapshot(pid)
    few = explore(pid, tmp_path, {"concepts": [direction("One"), direction("Two", "performance"), {"premise": "x"}]})
    assert few["error"]["code"] == "INVALID_INPUT" and "nothing was stored" in few["error"]["message"]
    assert explore(pid, tmp_path, "sorry, no JSON")["error"]["code"] == "INVALID_INPUT"
    assert snapshot(pid) == before


def test_selection_is_the_creators_separate_act_and_can_change(pid, tmp_path):
    confirmed(pid)
    a, b, c = (x["id"] for x in explore(pid, tmp_path, three())["data"]["concepts"])
    picked = mb("concepts", "select", "-p", pid, "--concept", a)
    assert picked["ok"] and picked["data"]["status"] == "selected" and picked["data"]["brief_version"] == 1
    d = mb("brief", "show", "-p", pid)["data"]["body"]["direction"]
    assert (d["concept_id"], d["approach"], d["selected_via"]) == (a, "metaphorical story", "chat") and d["selected_at"]
    again = mb("concepts", "choose", "-p", pid, "--concept", b)  # the existing command is the same operation
    assert again["ok"]
    state = {x["id"]: (x["status"], x["chosen"]) for x in mb("concepts", "list", "-p", pid)["data"]["concepts"]}
    assert state == {a: ("shortlisted", False), b: ("selected", True), c: ("explored", False)}
    conn = connect()
    assert conn.execute("SELECT concept_id FROM project WHERE id = ?", (pid,)).fetchone()[0] == b
    conn.close()
    assert mb("brief", "show", "-p", pid)["data"]["body"]["direction"]["approach"] == "performance"
    assert mb("concepts", "status", "-p", pid, "--concept", c, "--to", "selected")["error"]["code"] == "INVALID_INPUT"
    listed = mb("concepts", "status", "-p", pid, "--concept", c, "--to", "shortlisted")
    assert listed["data"]["selection_cleared"] is False

    # the selected direction is rejected: the selection is cleared and the decision is an open question
    gone = mb("concepts", "status", "-p", pid, "--concept", b, "--to", "rejected", "--reason", "too cold")["data"]
    assert gone["selection_cleared"] is True and gone["concept"]["reject_reason"] == "too cold"
    body = mb("brief", "show", "-p", pid)["data"]["body"]
    assert "concept_id" not in body["direction"] and "approach" not in body["direction"]
    assert body["open_questions"][-1]["id"] == gone["open_question"]["id"] and body["open_questions"][-1]["about"] == b
    conn = connect()
    assert conn.execute("SELECT concept_id FROM project WHERE id = ?", (pid,)).fetchone()[0] is None
    conn.close()


def test_selecting_after_approval_opens_a_revision(pid, tmp_path):
    confirmed(pid)
    a, b, _ = (x["id"] for x in explore(pid, tmp_path, three())["data"]["concepts"])
    mb("concepts", "select", "-p", pid, "--concept", a)
    assert mb("brief", "approve", "-p", pid)["ok"]
    out = mb("concepts", "select", "-p", pid, "--concept", b)
    assert out["data"]["brief_version"] == 2 and any("keeps its direction" in x for x in out["not_verified"])
    assert mb("brief", "show", "-p", pid)["data"]["body"]["direction"]["concept_id"] == a
    assert mb("brief", "show", "-p", pid, "--pending")["data"]["body"]["direction"]["concept_id"] == b
    assert {f["path"] for f in mb("brief", "diff", "-p", pid)["data"]["fields"]} >= {"direction.concept_id"}


# --- refinement (US7) ------------------------------------------------------------------------------------------

def test_combine_and_alternatives_keep_their_parents_from_the_request(pid, tmp_path):
    confirmed(pid)
    first = explore(pid, tmp_path, three())["data"]
    a, b, c = (x["id"] for x in first["concepts"])
    asked = mb("brief", "prompt", "-p", pid, "--kind", "combine", "--concepts", f"{a},{b}")
    assert asked["ok"] and asked["data"]["concepts"] == [a, b] and "Combine these directions" in asked["data"]["prompt"]
    reply = {"concepts": [direction("Unsent, On Stage", "experimental", "letters read to an empty room",
                                    took={a: "the letters", b: "the empty room", c: "a lie: nothing was taken"})],
             "parents": [c], "recommendation": {"concept": 0, "summary": "pick me"}}
    out = mb("brief", "ingest", "-p", pid, "--kind", "combine", "--concepts", f"{a},{b}",
             "--file", reply_file(tmp_path, reply))
    assert out["ok"], out
    made = out["data"]["concepts"][0]
    assert made["origin"] == "combined" and made["status"] == "explored"
    assert made["parents"] == [{"id": a, "took": "the letters"}, {"id": b, "took": "the empty room"}]
    before = {x["id"]: x for x in first["concepts"]}
    now = {x["id"]: x for x in mb("concepts", "list", "-p", pid)["data"]["concepts"]}
    assert all(now[k] == before[k] for k in (a, b, c)), "the parents are unchanged"
    alt = mb("brief", "prompt", "-p", pid, "--kind", "combine", "--concepts", c)
    assert "two alternatives" in alt["data"]["prompt"]
    out = mb("brief", "ingest", "-p", pid, "--kind", "combine", "--concepts", c,
             "--file", reply_file(tmp_path, {"concepts": [direction("Tide Table, Dry"),
                                                          direction("Tide Table, Flood")]}))
    assert [(x["origin"], x["parents"][0]["id"]) for x in out["data"]["concepts"]] == [("alternative", c)] * 2
    assert mb("brief", "ingest", "-p", pid, "--kind", "combine", "--file", reply_file(tmp_path, reply))["error"][
        "code"] == "INVALID_INPUT"
    assert mb("concepts", "show", "-p", pid, "--concept", made["id"])["data"]["concept"]["parents"] == made["parents"]


def test_a_rejected_recommendation_and_its_reason_reach_the_next_exploration(pid, tmp_path):
    confirmed(pid)
    first = explore(pid, tmp_path, three())["data"]
    no = mb("concepts", "recommendation", "-p", pid, "--set", first["set"]["id"], "--reject",
            "--reason", "too pretty, I want it rougher")
    assert no["data"]["set"]["recommendation_state"] == "rejected"
    mb("concepts", "status", "-p", pid, "--concept", first["concepts"][2]["id"], "--to", "rejected",
       "--reason", "no sea")
    prompt = mb("brief", "prompt", "-p", pid, "--kind", "concepts")["data"]["prompt"]
    assert '"title": "Unsent", "reason": "too pretty, I want it rougher"' in prompt
    assert '"title": "Tide Table", "reason": "no sea"' in prompt


def test_a_challenge_is_a_review_that_changes_nothing(pid, tmp_path):
    confirmed(pid)
    a = explore(pid, tmp_path, three())["data"]["concepts"][0]["id"]
    reply = {"verdict": "revise", "summary": "The ending is announced, not earned.",
             "findings": [{"observation": "relief arrives with no turn before it",
                           "audience_impact": "they are told to feel release", "implication": "the arc has no peak",
                           "recommendation": "let the thread snap before the last boat"}],
             "proposals": [{"section": "intention", "text": "rewritten", "provenance": "confirmed"}]}
    for about, stage in ((None, "brief"), (a, "concept")):
        asked = mb("brief", "prompt", "-p", pid, "--kind", "challenge", *(["--about", about] if about else []))
        assert asked["ok"] and asked["data"]["stage"] == stage and "You change nothing" in asked["data"]["prompt"]
        before = snapshot(pid)
        out = mb("brief", "ingest", "-p", pid, "--kind", "challenge", "--file", reply_file(tmp_path, reply),
                 *(["--about", about] if about else []))
        assert out["ok"], out
        assert out["data"]["stage"] == stage and out["data"]["critique"]["verdict"] == "revise"
        after = snapshot(pid)
        assert after["creative_brief"] == before["creative_brief"] and after["concept"] == before["concept"]
    listed = mb("critique", "list", "-p", pid)["data"]["critiques"]
    assert sorted(c["stage"] for c in listed) == ["brief", "concept"]
    assert any("open revise review by the creative developer (brief)" in x
               for x in mb("brief", "approve", "-p", pid)["not_verified"])
    assert mb("brief", "ingest", "-p", pid, "--kind", "challenge",
              "--file", reply_file(tmp_path, {"verdict": "great", "findings": []}))["error"]["code"] == "INVALID_INPUT"


def test_concept_kinds_need_consent_like_discovery(pid, tmp_path):
    confirmed(pid)
    a = explore(pid, tmp_path, three())["data"]["concepts"][0]["id"]
    mb("assist", "-p", pid, "--pause", "--note", "hold on")
    for args in (("prompt", "--kind", "concepts"), ("prompt", "--kind", "combine", "--concepts", a),
                 ("prompt", "--kind", "challenge"),
                 ("ingest", "--kind", "concepts", "--file", reply_file(tmp_path, three())),
                 ("ingest", "--kind", "challenge", "--file", reply_file(tmp_path, {"verdict": "ready"}))):
        assert mb("brief", args[0], "-p", pid, *args[1:])["error"]["code"] == "CONSENT_REQUIRED", args
    assert mb("concepts", "select", "-p", pid, "--concept", a)["ok"], "the creator's own acts need no consent"


def test_legacy_concepts_are_unchanged_without_a_brief(mb_home, monkeypatch, tmp_path):
    monkeypatch.setenv("MB_BACKEND", "stub")
    p = new_project(title="Template")
    legacy = reply_file(tmp_path, {"concepts": [
        {"title": "Glass", "premise": "p", "hero_image_idea": "h", "sample_shots": ["a", "b"]}, {"title": "Thread"}]})
    added = mb("concepts", "add", "-p", p, "--file", legacy)
    assert added["ok"] and [set(c) for c in added["data"]["concepts"]] == [{"id", "title", "premise"}] * 2
    glass, thread = (c["id"] for c in added["data"]["concepts"])
    chosen = mb("concepts", "choose", "-p", p, "--concept", glass)
    assert chosen["ok"] and chosen["data"]["chosen"] == "Glass"
    mb("concepts", "choose", "-p", p, "--concept", thread)
    rows = {c["title"]: c for c in mb("concepts", "list", "-p", p)["data"]["concepts"]}
    assert (rows["Glass"]["status"], rows["Thread"]["status"], rows["Thread"]["chosen"]) == (
        "shortlisted", "selected", True)
    assert rows["Glass"]["origin"] == "brainstorm" and rows["Glass"]["sample_shots"] == ["a", "b"]
    assert mb("brief", "history", "-p", p)["data"]["versions"] == [], "choosing a concept never creates a brief"
    assert mb("concepts", "choose", "-p", p, "--concept", "NOPE")["error"]["code"] == "NOT_FOUND"


def test_concept_sets_and_fields_survive_export_and_import(pid, tmp_path):
    confirmed(pid)
    first = explore(pid, tmp_path, three())["data"]
    a, b, _ = (x["id"] for x in first["concepts"])
    mb("brief", "ingest", "-p", pid, "--kind", "combine", "--concepts", f"{a},{b}", "--file", reply_file(
        tmp_path, {"concepts": [direction("Both", "experimental", "letters to an empty room", took={a: "letters"})]}))
    mb("concepts", "recommendation", "-p", pid, "--set", first["set"]["id"], "--reject", "--reason", "too pretty")
    mb("concepts", "select", "-p", pid, "--concept", a)
    mb("brief", "approve", "-p", pid)
    assert mb("export", "-p", pid, "--out", tmp_path / "exp", "--no-media")["ok"]
    new = mb("import", "--file", tmp_path / "exp")["project"]
    old_c, new_c = (mb("concepts", "list", "-p", x)["data"] for x in (pid, new))
    strip = ("id", "set_id", "parents")
    assert [{k: v for k, v in c.items() if k not in strip} for c in new_c["concepts"]] == [
        {k: v for k, v in c.items() if k not in strip} for c in old_c["concepts"]]
    ids = {o["id"]: n["id"] for o, n in zip(old_c["concepts"], new_c["concepts"], strict=True)}
    assert new_c["concepts"][3]["parents"] == [{"id": ids[a], "took": "letters"}, {"id": ids[b], "took": ""}]
    assert new_c["concepts"][0]["set_id"] == new_c["sets"][0]["id"] != old_c["sets"][0]["id"]
    s = new_c["sets"][0]
    assert s["recommendation"]["concept_id"] == ids[a] and s["recommendation_state"] == "rejected"
    assert s["reject_reason"] == "too pretty" and s["brief_id"]
    assert mb("brief", "show", "-p", new)["data"]["body"]["direction"]["concept_id"] == ids[a]
    conn = connect()
    assert conn.execute("SELECT concept_id FROM project WHERE id = ?", (new,)).fetchone()[0] == ids[a]
    conn.close()
