"""Tests for the AI pipeline, with a fake AI so they run offline, free and the same every time."""
import json

import ask


def fake_llm(plan):
    """Return a stand-in for call_llm: the planner gets `plan`, the answer step gets fixed text."""
    calls = []

    def call_llm(system, user, schema=None):
        calls.append({"system": system, "user": user, "schema": schema})
        return json.dumps(plan) if schema else "fake answer"
    return call_llm, calls


PLAN = {"text": "apartments", "authorities": ["Galway County Council"], "decision": "refused",
        "received_from": None, "received_to": None, "group_by": "authority"}


def test_plan_drops_councils_that_do_not_exist(con, monkeypatch):
    llm, _ = fake_llm({**PLAN, "authorities": ["Galway County Council", "Atlantis Council"]})
    monkeypatch.setattr(ask, "call_llm", llm)
    filters, _, _ = ask.ask("refused apartments in galway?", con=con)
    assert filters["authorities"] == ["Galway County Council"]


def test_stats_cover_all_decisions_even_when_question_is_about_refusals(con, monkeypatch):
    # Regression test for the "0% grant rate" bug we found on real data.
    llm, _ = fake_llm(PLAN)
    monkeypatch.setattr(ask, "call_llm", llm)
    _, results, _ = ask.ask("Which council refuses more apartments?", con=con)
    assert results["total_matches"] == 1                       # only refused apartments
    county = results["stats"][0]
    assert (county["granted"], county["refused"]) == (1, 1)    # but stats include granted too
    assert county["grant_rate"] == 0.5


def test_answer_step_only_sees_our_data(con, monkeypatch):
    llm, calls = fake_llm(PLAN)
    monkeypatch.setattr(ask, "call_llm", llm)
    _, _, reply = ask.ask("Which council refuses more apartments?", con=con)
    assert reply == "fake answer"
    answer_prompt = calls[1]["user"]
    assert "T003" in answer_prompt                             # the real matching application
    assert calls[0]["schema"]["properties"]["authorities"]["items"]["enum"] == [
        "Galway City Council", "Galway County Council"]        # planner can only pick real councils
