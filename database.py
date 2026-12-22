import sqlite3
import time

DB_NAME = "election.db"


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student',
            roll_no TEXT DEFAULT '',
            semester TEXT DEFAULT ''
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            position TEXT NOT NULL,
            manifesto TEXT NOT NULL,
            photo TEXT DEFAULT '',
            roll_no TEXT DEFAULT '',
            semester TEXT DEFAULT ''
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            candidate_id INTEGER NOT NULL,
            position TEXT NOT NULL,
            receipt_code TEXT UNIQUE NOT NULL,
            UNIQUE(user_id, position)
        )
    """)

    default_end = int(time.time()) + 6 * 3600
    c.execute("""
        CREATE TABLE IF NOT EXISTS election_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            status TEXT NOT NULL DEFAULT 'open',
            ends_at INTEGER NOT NULL DEFAULT 0
        )
    """)

    # Pehle existing tables par safe migrations chalayein
    for table, column, definition in [
        ("users", "roll_no", "TEXT DEFAULT ''"),
        ("users", "semester", "TEXT DEFAULT ''"),
        ("candidates", "photo", "TEXT DEFAULT ''"),
        ("candidates", "roll_no", "TEXT DEFAULT ''"),
        ("candidates", "semester", "TEXT DEFAULT ''"),
        ("election_settings", "ends_at", "INTEGER NOT NULL DEFAULT 0"),
    ]:
        try:
            c.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        except sqlite3.OperationalError:
            pass

    # Phir default row insert aur ends_at backfill karein
    c.execute(
        "INSERT OR IGNORE INTO election_settings (id, status, ends_at) VALUES (1, 'open', ?)",
        (default_end,),
    )
    c.execute(
        "UPDATE election_settings SET ends_at = ? WHERE id = 1 AND (ends_at IS NULL OR ends_at <= 0)",
        (default_end,),
    )

    conn.commit()
    conn.close()


def get_election_settings():
    conn = get_db()
    row = conn.execute("SELECT status, ends_at FROM election_settings WHERE id = 1").fetchone()
    conn.close()
    if not row:
        return {"status": "open", "ends_at": int(time.time()) + 6 * 3600}
    return {"status": row["status"], "ends_at": int(row["ends_at"] or 0)}


def get_election_status():
    return get_election_settings()["status"]


def set_election_status(new_status):
    if new_status not in ("open", "paused", "closed"):
        return
    conn = get_db()
    conn.execute("UPDATE election_settings SET status = ? WHERE id = 1", (new_status,))
    conn.commit()
    conn.close()


def set_election_ends_at(ends_at):
    ends_at = int(ends_at)
    conn = get_db()
    conn.execute("UPDATE election_settings SET ends_at = ? WHERE id = 1", (ends_at,))
    conn.commit()
    conn.close()


def extend_election_time(hours):
    hours = float(hours)
    delta = int(hours * 3600)
    now = int(time.time())
    settings = get_election_settings()
    base = settings["ends_at"] if settings["ends_at"] > now else now
    new_ends_at = base + delta
    set_election_ends_at(new_ends_at)
    return new_ends_at