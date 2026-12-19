"""Tests for searching and counting in db.py."""
import pytest

import db


def test_search_understands_word_forms(con):
    total, rows = db.search(con, "apartment")          # singular finds "apartments"
    assert total == 3


def test_search_filters_combine(con):
    total, _ = db.search(con, "apartments", authority="Galway County Council", decision="refused")
    assert total == 1
    total, _ = db.search(con, received_from="2025-01-01", received_to="2025-12-31")
    assert total == 2


def test_search_is_safe_from_odd_input(con):
    total, _ = db.search(con, 'x" OR 1=1; DROP TABLE applications; --')
    assert total == 0
    assert db.search(con)[0] == 6                      # table still there


def test_grant_rate_ignores_pending(con):
    rows = {r["key"]: r for r in db.stats(con, "authority")}
    county = rows["Galway County Council"]
    assert (county["granted"], county["refused"], county["pending"]) == (1, 2, 1)
    assert county["grant_rate"] == round(1 / 3, 3)     # pending is not counted as a failure


def test_stats_only_allow_known_groupings(con):
    with pytest.raises(ValueError):
        db.stats(con, "anything; DROP TABLE applications")
