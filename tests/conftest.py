"""Shared test setup: a small in-memory database with made-up applications (no internet needed)."""
import pytest

import db

FAKE_APPS = [
    # authority,             number,  description,                              decision,   received,     units
    ("Galway City Council",   "T001", "Construction of 120 apartments",          "granted",  "2024-02-10", 120),
    ("Galway City Council",   "T002", "Change of use of shop to cafe",           "refused",  "2024-03-05", 0),
    ("Galway County Council", "T003", "Construction of 6 apartments",            "refused",  "2024-06-20", 6),
    ("Galway County Council", "T004", "Construction of 3 apartments",            "granted",  "2025-01-15", 3),
    ("Galway County Council", "T005", "Solar farm with battery storage",         "refused",  "2025-05-11", 0),
    ("Galway County Council", "T006", "Rear extension to dwelling",              "pending",  "2026-07-01", 0),
]


@pytest.fixture
def con():
    connection = db.connect(":memory:")   # a throwaway database that lives only in memory
    db.save(connection, [
        {"authority": a, "app_number": n, "description": d, "address": "Galway", "decision": dec,
         "decision_raw": dec.upper(), "received": r, "decision_date": None, "units": u,
         "appeal_ref": None, "link": None, "lat": 53.27, "lon": -9.05}
        for a, n, d, dec, r, u in FAKE_APPS
    ])
    return connection
