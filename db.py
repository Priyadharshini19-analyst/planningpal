"""The local database: one SQLite file with a table of applications and a full-text index."""
import re
import sqlite3

DB_PATH = "planning.sqlite3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
  id INTEGER PRIMARY KEY,
  authority TEXT NOT NULL,
  app_number TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  address TEXT NOT NULL DEFAULT '',
  decision TEXT NOT NULL,          -- cleaned: granted / refused / pending / withdrawn / invalid / other
  decision_raw TEXT,               -- the council's own wording, kept for reference
  received TEXT,                   -- YYYY-MM-DD
  decision_date TEXT,
  units INTEGER,
  appeal_ref TEXT,
  link TEXT,
  lat REAL,
  lon REAL,
  UNIQUE(authority, app_number)
);
CREATE VIRTUAL TABLE IF NOT EXISTS app_search USING fts5(
  description, address, content='applications', content_rowid='id',
  tokenize='porter unicode61'
);
CREATE TRIGGER IF NOT EXISTS app_ai AFTER INSERT ON applications BEGIN
  INSERT INTO app_search(rowid, description, address) VALUES (new.id, new.description, new.address);
END;
CREATE TRIGGER IF NOT EXISTS app_ad AFTER DELETE ON applications BEGIN
  INSERT INTO app_search(app_search, rowid, description, address)
  VALUES ('delete', old.id, old.description, old.address);
END;
CREATE TRIGGER IF NOT EXISTS app_au AFTER UPDATE ON applications BEGIN
  INSERT INTO app_search(app_search, rowid, description, address)
  VALUES ('delete', old.id, old.description, old.address);
  INSERT INTO app_search(rowid, description, address) VALUES (new.id, new.description, new.address);
END;
"""

COLUMNS = ["authority", "app_number", "description", "address", "decision", "decision_raw",
           "received", "decision_date", "units", "appeal_ref", "link", "lat", "lon"]


def connect(path=DB_PATH):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row  # rows behave like dicts
    con.executescript(SCHEMA)
    return con


def save(con, records):
    """Insert new applications, or update ones we already have (an 'upsert')."""
    cols = ", ".join(COLUMNS)
    marks = ", ".join(f":{c}" for c in COLUMNS)
    updates = ", ".join(f"{c}=excluded.{c}" for c in COLUMNS[2:])
    sql = (f"INSERT INTO applications ({cols}) VALUES ({marks}) "
           f"ON CONFLICT(authority, app_number) DO UPDATE SET {updates}")
    with con:  # one transaction: all rows saved, or none
        con.executemany(sql, records)
    return len(records)


def fts_query(text):
    """Make user text safe for the full-text index: quote each word, match any of them."""
    words = [w for w in re.findall(r"\w+", text.lower()) if len(w) > 1]
    return " OR ".join(f'"{w}"' for w in dict.fromkeys(words)) or None


def _where(text=None, authority=None, decision=None, received_from=None, received_to=None):
    """Build the JOIN, WHERE and parameters shared by search() and stats().

    authority can be one council name or a list of them.
    received_from / received_to are dates as 'YYYY-MM-DD' (both inclusive).
    """
    joins, where, params = "", [], []
    q = fts_query(text) if text else None
    if q:
        joins = "JOIN app_search ON app_search.rowid = a.id"
        where.append("app_search MATCH ?")
        params.append(q)
    if authority:
        names = [authority] if isinstance(authority, str) else list(authority)
        where.append(f"a.authority IN ({', '.join('?' * len(names))})")
        params += names
    if decision:
        where.append("a.decision = ?")
        params.append(decision)
    if received_from:
        where.append("a.received >= ?")
        params.append(received_from)
    if received_to:
        where.append("a.received <= ?")
        params.append(received_to)
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    return joins, where_sql, params, q


def search(con, text=None, authority=None, decision=None, limit=10,
           received_from=None, received_to=None):
    joins, where_sql, params, q = _where(text, authority, decision, received_from, received_to)
    order = "bm25(app_search)" if q else "a.received DESC"
    total = con.execute(f"SELECT count(*) FROM applications a {joins} {where_sql}", params).fetchone()[0]
    rows = con.execute(f"SELECT a.* FROM applications a {joins} {where_sql} ORDER BY {order} LIMIT ?",
                       params + [limit]).fetchall()
    return total, rows


# Allowed ways to group. Only these exact strings ever go into the SQL.
GROUPS = {
    "authority": "a.authority",
    "year": "substr(a.received, 1, 4)",
    "decision": "a.decision",
}


def stats(con, group_by="authority", text=None, authority=None, decision=None,
          received_from=None, received_to=None):
    """Count applications per group, and work out the grant rate."""
    if group_by not in GROUPS:
        raise ValueError(f"group_by must be one of {list(GROUPS)}")
    joins, where_sql, params, _ = _where(text, authority, decision, received_from, received_to)
    key = GROUPS[group_by]
    sort = "key" if group_by == "year" else "total DESC"
    sql = f"""
        SELECT {key} AS key,
               count(*) AS total,
               sum(a.decision = 'granted') AS granted,
               sum(a.decision = 'refused') AS refused,
               sum(a.decision = 'pending') AS pending
        FROM applications a {joins} {where_sql}
        GROUP BY key ORDER BY {sort}"""
    results = []
    for r in con.execute(sql, params):
        row = dict(r)
        decided = row["granted"] + row["refused"]
        # Grant rate only counts applications that were actually decided.
        row["grant_rate"] = round(row["granted"] / decided, 3) if decided else None
        results.append(row)
    return results


def authorities(con):
    """The council names in the database. The AI may only pick from these."""
    return [r[0] for r in con.execute("SELECT DISTINCT authority FROM applications ORDER BY 1")]