"""Tests for the cleaning rules in ingest.py."""
from ingest import FIELDS, clean_decision, to_date


def test_council_wordings_map_to_clean_categories():
    assert clean_decision("CONDITIONAL", "Finalised") == "granted"
    assert clean_decision("GRANT PERMISSION", None) == "granted"
    assert clean_decision("REFUSE PERMISSION", None) == "refused"   # contains "PERMISSION" too
    assert clean_decision("N/A", None) == "pending"                 # the bug our data check found
    assert clean_decision("", None) == "pending"
    assert clean_decision(None, "Withdrawn") == "withdrawn"
    assert clean_decision("Split decision", None) == "other"


def test_dates_convert_from_milliseconds():
    assert to_date(1707523200000) == "2024-02-10"
    assert to_date(None) is None


def test_we_never_download_applicant_personal_data():
    for field in ("ApplicantForename", "ApplicantSurname", "ApplicantAddress"):
        assert field not in FIELDS
