"""Search the local database.

Usage:  python search.py apartments
        python search.py "solar farm" --decision refused
"""
import argparse

import db

parser = argparse.ArgumentParser()
parser.add_argument("text", nargs="?", help="words to look for in the description or address")
parser.add_argument("--authority", help='e.g. "Galway City Council"')
parser.add_argument("--decision", choices=["granted", "refused", "pending", "withdrawn", "invalid", "other"])
parser.add_argument("--limit", type=int, default=10)
args = parser.parse_args()

con = db.connect()
total, rows = db.search(con, args.text, args.authority, args.decision, args.limit)
print(f"{total} matching applications (showing {len(rows)})\n")
for r in rows:
    print(f"[{r['authority']} {r['app_number']}]  {r['received']}  {r['decision'].upper()}")
    print(f"   {r['description'][:150]}")
    print(f"   {r['address']}\n")