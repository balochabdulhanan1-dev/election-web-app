import json
import sqlite3
from pathlib import Path
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "election.db"

SEED_CANDIDATES = [
    (
        "President",
        "Ayesha Tariq",
        "Computer Science · 3rd Year",
        "Transparent budgets, monthly open town halls, and student-led tech workshops.",
    ),
    (
        "President",
        "Bilal Ahmed",
        "Electrical Engineering · 3rd Year",
        "Better campus study lounges, extended library hours, and inter-society events.",
    ),
    (
        "President",
        "Zainab Raza",
        "Business Administration · 2nd Year",
        "Stronger career mentorship, industry mixers, and clear club funding rules.",
    ),
    (
        "Vice President",
        "Hamza Mahmood",
        "Software Engineering · 3rd Year",
        "Streamlined event approvals and real-time student feedback tracking.",
    ),
    (
        "Vice President",
        "Maham Khalid",
        "Economics · 2nd Year",
        "Inclusive welfare initiatives, wellness week, and fair committee representation.",
    ),
    (
        "General Secretary",
        "Usman Farooq",
        "Information Technology · 2nd Year",
        "Public meeting minutes, clear election timelines, and digital club directory.",
    ),
    (
        "General Secretary",
        "Hira Siddiqui",
        "Media & Communications · 3rd Year",
        "Timely announcements, visual event recaps, and accessible student portals.",
    ),
]


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                student_id TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                department TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS candidates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                position TEXT NOT NULL,
                name TEXT NOT NULL,
                department TEXT NOT NULL,
                manifesto TEXT NOT NULL,
                votes INTEGER NOT NULL DEFAULT 0
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS student_votes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                position TEXT NOT NULL,
                candidate_id INTEGER NOT NULL,
                voted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(student_id, position),
                FOREIGN KEY (candidate_id) REFERENCES candidates(id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS voting_receipts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                receipt_code TEXT NOT NULL UNIQUE,
                student_id TEXT NOT NULL,
                votes_json TEXT NOT NULL,
                submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        count = conn.execute("SELECT COUNT(*) AS total FROM candidates;").fetchone()["total"]
        if count == 0:
            conn.executemany(
                """
                INSERT INTO candidates (position, name, department, manifesto, votes)
                VALUES (?, ?, ?, ?, 0);
                """,
                SEED_CANDIDATES,
            )


def register_student(
    full_name: str,
    student_id: str,
    email: str,
    department: str,
    password: str,
) -> tuple[bool, str]:
    clean_name = full_name.strip()
    clean_sid = student_id.strip().upper()
    clean_email = email.strip().lower()
    clean_dept = department.strip()

    if not (clean_name and clean_sid and clean_email and clean_dept and password):
        return False, "All student registration fields are required."

    if len(password) < 6:
        return False, "Password must be at least 6 characters long."

    password_hash = generate_password_hash(password)

    try:
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO students (full_name, student_id, email, department, password_hash)
                VALUES (?, ?, ?, ?, ?);
                """,
                (clean_name, clean_sid, clean_email, clean_dept, password_hash),
            )
    except sqlite3.IntegrityError:
        return False, "A student account with that Student ID or Email already exists."

    return True, f"Account created for {clean_name} ({clean_sid}). You can now log in."


def authenticate_student(identifier: str, password: str) -> tuple[bool, str, dict | None]:
    clean_id = identifier.strip()
    if not clean_id or not password:
        return False, "Please enter your Student ID / Email and password.", None

    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT id, full_name, student_id, email, department, password_hash
            FROM students
            WHERE UPPER(student_id) = UPPER(?) OR LOWER(email) = LOWER(?);
            """,
            (clean_id, clean_id),
        ).fetchone()

    if not row or not check_password_hash(row["password_hash"], password):
        return False, "Invalid Student ID/Email or password.", None

    student_profile = {
        "id": row["id"],
        "full_name": row["full_name"],
        "student_id": row["student_id"],
        "email": row["email"],
        "department": row["department"],
    }
    return True, f"Welcome back, {row['full_name']}!", student_profile


def get_student_by_id(student_id: str) -> dict | None:
    if not student_id or not isinstance(student_id, str):
        return None
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT id, full_name, student_id, email, department, created_at
            FROM students
            WHERE UPPER(student_id) = UPPER(?);
            """,
            (student_id.strip(),),
        ).fetchone()
    return dict(row) if row else None


def get_candidates_by_position() -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = {}
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, position, name, department, manifesto, votes
            FROM candidates
            ORDER BY id ASC;
            """
        ).fetchall()

    for row in rows:
        item = dict(row)
        grouped.setdefault(item["position"], []).append(item)
    return grouped


def get_all_candidates() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, position, name, department, manifesto, votes
            FROM candidates
            ORDER BY position ASC, id ASC;
            """
        ).fetchall()
    return [dict(r) for r in rows]


def add_candidate(position: str, name: str, department: str, manifesto: str) -> tuple[bool, str]:
    pos = position.strip()
    cand_name = name.strip()
    dept = department.strip()
    pitch = manifesto.strip()

    if not (pos and cand_name and dept and pitch):
        return False, "All fields (Position, Name, Department, Manifesto) are required."

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO candidates (position, name, department, manifesto, votes)
            VALUES (?, ?, ?, ?, 0);
            """,
            (pos, cand_name, dept, pitch),
        )
    return True, f"Candidate '{cand_name}' added to {pos}."


def delete_candidate(candidate_id: int) -> tuple[bool, str]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT name FROM candidates WHERE id = ?;",
            (candidate_id,),
        ).fetchone()
        if not row:
            return False, "Candidate not found."

        conn.execute("DELETE FROM candidates WHERE id = ?;", (candidate_id,))
    return True, f"Candidate '{row['name']}' removed."


def reset_election_votes() -> str:
    with get_connection() as conn:
        conn.execute("UPDATE candidates SET votes = 0;")
        conn.execute("DELETE FROM student_votes;")
        conn.execute("DELETE FROM voting_receipts;")
    return "All vote counts, per-position ballots, and receipts have been reset."


def cast_student_votes(student_id: str, selections: dict[str, int]) -> tuple[bool, str]:
    cleaned_id = student_id.strip().upper()
    if not cleaned_id:
        return False, "Student session is missing a valid Student ID."

    if not selections:
        return False, "Please select at least one candidate to submit your vote."

    with get_connection() as conn:
        existing_rows = conn.execute(
            "SELECT position FROM student_votes WHERE student_id = ?;",
            (cleaned_id,),
        ).fetchall()
        already_voted_positions = {r["position"] for r in existing_rows}

        newly_recorded: list[dict] = []

        for position, candidate_id in selections.items():
            if position in already_voted_positions:
                return False, f"You have already cast your vote for {position} (1 vote per position)."

            cand = conn.execute(
                "SELECT id, name, department FROM candidates WHERE id = ? AND position = ?;",
                (candidate_id, position),
            ).fetchone()
            if not cand:
                return False, f"Invalid candidate selected for {position}."

            conn.execute(
                """
                INSERT INTO student_votes (student_id, position, candidate_id)
                VALUES (?, ?, ?);
                """,
                (cleaned_id, position, candidate_id),
            )
            conn.execute(
                "UPDATE candidates SET votes = votes + 1 WHERE id = ?;",
                (candidate_id,),
            )
            newly_recorded.append(
                {
                    "position": position,
                    "candidate_id": cand["id"],
                    "candidate_name": cand["name"],
                    "department": cand["department"],
                }
            )

        if not newly_recorded:
            return False, "No new position votes were recorded."

        next_num = conn.execute(
            "SELECT COUNT(*) + 1 AS n FROM voting_receipts;"
        ).fetchone()["n"]
        receipt_code = f"RCP-{cleaned_id}-{next_num:04d}"
        conn.execute(
            """
            INSERT INTO voting_receipts (receipt_code, student_id, votes_json)
            VALUES (?, ?, ?);
            """,
            (receipt_code, cleaned_id, json.dumps(newly_recorded)),
        )

    return True, f"Vote submitted! Receipt {receipt_code} saved in your voting history."


def get_student_voting_record(student_id: str) -> dict:
    cleaned_id = student_id.strip().upper()
    with get_connection() as conn:
        cast_rows = conn.execute(
            """
            SELECT sv.position, sv.voted_at, c.id AS candidate_id, c.name AS candidate_name, c.department, c.manifesto
            FROM student_votes sv
            JOIN candidates c ON sv.candidate_id = c.id
            WHERE sv.student_id = ?
            ORDER BY sv.voted_at DESC, sv.id DESC;
            """,
            (cleaned_id,),
        ).fetchall()

        receipt_rows = conn.execute(
            """
            SELECT receipt_code, votes_json, submitted_at
            FROM voting_receipts
            WHERE student_id = ?
            ORDER BY id DESC;
            """,
            (cleaned_id,),
        ).fetchall()

    voted_map = {r["position"]: dict(r) for r in cast_rows}
    receipts = []
    for rec in receipt_rows:
        try:
            items = json.loads(rec["votes_json"])
        except (TypeError, json.JSONDecodeError):
            items = []
        if not isinstance(items, list):
            items = []
        receipts.append(
            {
                "receipt_code": rec["receipt_code"],
                "submitted_at": rec["submitted_at"],
                "items": items,
                "votes_list": items,
            }
        )

    return {
        "voted_map": voted_map,
        "voted_positions": list(voted_map.keys()),
        "receipts": receipts,
    }


def get_results_summary() -> dict:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, position, name, department, manifesto, votes
            FROM candidates
            ORDER BY position ASC, votes DESC, id ASC;
            """
        ).fetchall()
        unique_voters = conn.execute(
            "SELECT COUNT(DISTINCT student_id) AS count FROM student_votes;"
        ).fetchone()["count"]
        total_registered = conn.execute(
            "SELECT COUNT(*) AS count FROM students;"
        ).fetchone()["count"]
        total_ballots_cast = conn.execute(
            "SELECT COALESCE(SUM(votes), 0) AS total FROM candidates;"
        ).fetchone()["total"]

    turnout_pct = (
        round((unique_voters / total_registered) * 100, 1)
        if total_registered > 0
        else 0.0
    )

    positions_data: dict[str, dict] = {}
    for row in rows:
        item = dict(row)
        pos = item["position"]
        if pos not in positions_data:
            positions_data[pos] = {
                "position": pos,
                "total_votes": 0,
                "candidates": [],
            }
        positions_data[pos]["total_votes"] += item["votes"]
        positions_data[pos]["candidates"].append(item)

    ordered_positions = ["President", "Vice President", "General Secretary"]
    remaining = [p for p in positions_data.keys() if p not in ordered_positions]
    final_positions = []

    for pos in ordered_positions + remaining:
        if pos not in positions_data:
            continue
        group = positions_data[pos]
        pos_total = group["total_votes"]
        cands = group["candidates"]
        top_votes = cands[0]["votes"] if cands else 0
        second_votes = cands[1]["votes"] if len(cands) > 1 else 0
        top_scorers = [c for c in cands if c["votes"] == top_votes and top_votes > 0]
        is_tie = len(top_scorers) > 1
        winner = top_scorers[0] if (len(top_scorers) == 1) else None
        margin = (top_votes - second_votes) if winner else 0

        enriched = []
        for cand in cands:
            pct = round((cand["votes"] / pos_total) * 100, 1) if pos_total > 0 else 0.0
            is_leader = pos_total > 0 and cand["votes"] == top_votes
            enriched.append(
                {
                    **cand,
                    "percentage": pct,
                    "is_leader": is_leader,
                }
            )

        final_positions.append(
            {
                "position": pos,
                "total_votes": pos_total,
                "candidates": enriched,
                "winner": winner,
                "is_tie": is_tie,
                "tie_names": [c["name"] for c in top_scorers] if is_tie else [],
                "margin": margin,
            }
        )

    return {
        "total_voters": unique_voters,
        "total_registered": total_registered,
        "total_ballots_cast": total_ballots_cast,
        "turnout_pct": turnout_pct,
        "positions": final_positions,
    }