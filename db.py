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


def search(con, text=None, authority=None, decision=None, limit=10):
    joins, where, params = "", [], []
    q = fts_query(text) if text else None
    if q:
        joins = "JOIN app_search ON app_search.rowid = a.id"
        where.append("app_search MATCH ?")
        params.append(q)
    if authority:
        where.append("a.authority = ?")
        params.append(authority)
    if decision:
        where.append("a.decision = ?")
        params.append(decision)
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    order = "bm25(app_search)" if q else "a.received DESC"
    total = con.execute(f"SELECT count(*) FROM applications a {joins} {where_sql}", params).fetchone()[0]
    rows = con.execute(f"SELECT a.* FROM applications a {joins} {where_sql} ORDER BY {order} LIMIT ?",
                       params + [limit]).fetchall()
    return total, rows