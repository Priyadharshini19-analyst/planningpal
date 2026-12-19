"""Counts and grant rates from the local database.

Usage:  python stats.py --by authority
        python stats.py --by year apartments
        python stats.py --check-other
"""
import argparse

import db

parser = argparse.ArgumentParser()
parser.add_argument("text", nargs="?", help="only count applications matching these words")
parser.add_argument("--by", default="authority", choices=list(db.GROUPS))
parser.add_argument("--authority")
parser.add_argument("--check-other", action="store_true",
                    help="show the raw council wording behind the 'other' category")
args = parser.parse_args()
con = db.connect()

if args.check_other:
    print("Raw decisions we could not categorise:\n")
    for raw, n in con.execute("""SELECT decision_raw, count(*) FROM applications
                                 WHERE decision = 'other' GROUP BY decision_raw ORDER BY 2 DESC"""):
        print(f"  {n:5}  {raw!r}")
else:
    rows = db.stats(con, args.by, args.text, args.authority)
    print(f"{args.by:<26} {'total':>6} {'granted':>8} {'refused':>8} {'pending':>8} {'grant rate':>11}")
    for r in rows:
        rate = f"{r['grant_rate']:.0%}" if r["grant_rate"] is not None else "-"
        print(f"{str(r['key']):<26} {r['total']:>6} {r['granted']:>8} {r['refused']:>8} {r['pending']:>8} {rate:>11}")