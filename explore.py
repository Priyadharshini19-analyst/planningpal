import json
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone

URL = ("https://services.arcgis.com/NzlPQPKn5QF9v2US/arcgis/rest/services/"
       "IrishPlanningApplications/FeatureServer/0/query")

params = {
    "where": "PlanningAuthority = 'Galway City Council'",
    # Only the columns we need. We never ask for applicant names or addresses.
    "outFields": "ApplicationNumber,DevelopmentDescription,Decision,ReceivedDate",
    "resultRecordCount": 500,
    "f": "json",
}

with urllib.request.urlopen(URL + "?" + urllib.parse.urlencode(params)) as resp:
    data = json.load(resp)

records = [f["attributes"] for f in data["features"]]
print(f"Downloaded {len(records)} applications\n")

print("Decision values and how often each appears:")
for decision, count in Counter(r["Decision"] for r in records).most_common():
    print(f"  {count:4}  {decision!r}")

first = records[0]
received = datetime.fromtimestamp(first["ReceivedDate"] / 1000, tz=timezone.utc).date()
print(f"\nExample: {first['ApplicationNumber']} received {received}")
print(f"  {first['DevelopmentDescription']}")