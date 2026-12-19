"""Download planning applications, clean them, and save them in the local database.

Usage:  python ingest.py "Galway City Council" 2023-01-01
"""
import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

import db

URL = ("https://services.arcgis.com/NzlPQPKn5QF9v2US/arcgis/rest/services/"
       "IrishPlanningApplications/FeatureServer/0/query")

# Only what we need. Applicant names and addresses are never requested.
FIELDS = ["PlanningAuthority", "ApplicationNumber", "DevelopmentDescription", "DevelopmentAddress",
          "ApplicationStatus", "Decision", "ReceivedDate", "DecisionDate", "NumResidentialUnits",
          "AppealRefNumber", "LinkAppDetails"]
PAGE_SIZE = 2000  # the server's maximum per request


def download(authority, since):
    """Yield every matching record, page by page (the server returns at most 2000 at a time)."""
    where = "PlanningAuthority = '" + authority.replace("'", "''") + "'"
    if since:
        where += f" AND ReceivedDate >= DATE '{since}'"
    offset = 0
    while True:
        params = {"where": where, "outFields": ",".join(FIELDS), "outSR": "4326",
                  "orderByFields": "OBJECTID", "resultOffset": offset,
                  "resultRecordCount": PAGE_SIZE, "f": "json"}
        with urllib.request.urlopen(URL + "?" + urllib.parse.urlencode(params), timeout=60) as resp:
            data = json.load(resp)
        if "error" in data:
            raise RuntimeError(data["error"])
        yield from data["features"]
        print(f"  downloaded {offset + len(data['features'])} so far...")
        if not data.get("exceededTransferLimit"):
            break
        offset += len(data["features"])


def clean_decision(decision, status):
    """Each council words decisions differently. Map them all onto a few categories."""
    d, s = (decision or "").upper(), (status or "").upper()
    if "WITHDRAW" in d or "WITHDRAW" in s:
        return "withdrawn"
    if "INVALID" in d or "INVALID" in s:
        return "invalid"
    if "REFUS" in d:                       # check refusals first: "REFUSE PERMISSION" contains "PERMISSION"
        return "refused"
    if any(k in d for k in ("GRANT", "CONDITION", "APPROV", "PERMISSION")):
        return "granted"
    if d.strip() in ("", "N/A", "NA", "NONE", "PENDING"):   # "N/A" = no decision yet
        return "pending"
    return "other"


def to_date(ms):
    """ArcGIS dates are milliseconds since 1970. Turn them into YYYY-MM-DD."""
    if ms is None:
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date().isoformat()


def clean(feature):
    a = feature["attributes"]
    geo = feature.get("geometry") or {}
    return {
        "authority": a["PlanningAuthority"],
        "app_number": a["ApplicationNumber"],
        "description": " ".join((a["DevelopmentDescription"] or "").split()),
        "address": " ".join((a["DevelopmentAddress"] or "").split()),
        "decision": clean_decision(a["Decision"], a["ApplicationStatus"]),
        "decision_raw": a["Decision"],
        "received": to_date(a["ReceivedDate"]),
        "decision_date": to_date(a["DecisionDate"]),
        "units": a["NumResidentialUnits"],
        "appeal_ref": a["AppealRefNumber"] or None,
        "link": a["LinkAppDetails"],
        "lat": geo.get("y"),
        "lon": geo.get("x"),
    }


if __name__ == "__main__":
    authority = sys.argv[1] if len(sys.argv) > 1 else "Galway City Council"
    since = sys.argv[2] if len(sys.argv) > 2 else "2023-01-01"
    print(f"Downloading {authority} applications received since {since}")
    records = [clean(f) for f in download(authority, since)
               if f["attributes"].get("ApplicationNumber")]
    con = db.connect()
    db.save(con, records)
    total = con.execute("SELECT count(*) FROM applications").fetchone()[0]
    print(f"Saved {len(records)} applications. The database now holds {total}.")