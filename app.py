import csv
import io
import os
import time
import uuid
from datetime import datetime
from functools import wraps
from flask import Flask, Response, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from database import (
    extend_election_time,
    get_db,
    get_election_settings,
    get_election_status,
    init_db,
    set_election_ends_at,
    set_election_status,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")

UPLOAD_FOLDER = os.path.join("static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

init_db()


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        if session.get("role") != "admin":
            flash("Admin access required.", "danger")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated


def sync_election_expiry():
    settings = get_election_settings()
    now = int(time.time())
    if settings["status"] == "open" and settings["ends_at"] and now >= settings["ends_at"]:
        set_election_status("closed")
        settings["status"] = "closed"
    return settings


@app.route("/")
def index():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        roll_no = request.form.get("roll_no", "").strip()
        semester = request.form.get("semester", "").strip()
        password = request.form.get("password", "")

        conn = get_db()
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            conn.close()
            flash("Email already registered.", "danger")
            return redirect(url_for("register"))

        role = "admin" if conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"] == 0 else "student"
        conn.execute(
            """
            INSERT INTO users (name, email, password_hash, role, roll_no, semester)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (name, email, generate_password_hash(password), role, roll_no, semester),
        )
        conn.commit()
        conn.close()
        flash("Account created. Please log in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            session["roll_no"] = user["roll_no"]
            session["semester"] = user["semester"]
            return redirect(url_for("dashboard"))
        flash("Invalid credentials.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    settings = sync_election_expiry()
    conn = get_db()
    candidates = conn.execute(
        "SELECT id, name, position, manifesto, photo, roll_no, semester FROM candidates ORDER BY position, name"
    ).fetchall()
    receipts = conn.execute(
        "SELECT position, receipt_code FROM votes WHERE user_id = ?",
        (session["user_id"],),
    ).fetchall()
    conn.close()
    voted_positions = {r["position"]: r["receipt_code"] for r in receipts}
    return render_template(
        "dashboard.html",
        status=settings["status"],
        ends_at=settings["ends_at"],
        candidates=candidates,
        voted_positions=voted_positions,
    )


@app.route("/vote", methods=["POST"])
@login_required
def vote():
    settings = sync_election_expiry()
    if settings["status"] != "open":
        flash("Voting is currently paused or closed.", "warning")
        return redirect(url_for("dashboard"))

    candidate_id = request.form.get("candidate_id")
    conn = get_db()
    candidate = conn.execute("SELECT id, position FROM candidates WHERE id = ?", (candidate_id,)).fetchone()
    if not candidate:
        conn.close()
        flash("Candidate not found.", "danger")
        return redirect(url_for("dashboard"))

    receipt_code = f"RCP-{session['user_id']}-{uuid.uuid4().hex[:4].upper()}"
    try:
        conn.execute(
            """
            INSERT INTO votes (user_id, candidate_id, position, receipt_code)
            VALUES (?, ?, ?, ?)
            """,
            (session["user_id"], candidate["id"], candidate["position"], receipt_code),
        )
        conn.commit()
        flash(f"Vote recorded! Receipt: {receipt_code}", "success")
    except Exception:
        flash(f"You have already voted for {candidate['position']}.", "warning")
    finally:
        conn.close()
    return redirect(url_for("dashboard"))


@app.route("/admin")
@admin_required
def admin_panel():
    settings = sync_election_expiry()
    conn = get_db()
    candidates = conn.execute(
        "SELECT id, name, position, manifesto, photo, roll_no, semester FROM candidates ORDER BY position, name"
    ).fetchall()
    total_students = conn.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'student'").fetchone()["cnt"]
    total_votes = conn.execute("SELECT COUNT(*) AS cnt FROM votes").fetchone()["cnt"]
    conn.close()
    ends_at_iso = datetime.fromtimestamp(settings["ends_at"]).strftime("%Y-%m-%dT%H:%M") if settings["ends_at"] else ""
    return render_template(
        "admin.html",
        status=settings["status"],
        ends_at=settings["ends_at"],
        ends_at_iso=ends_at_iso,
        candidates=candidates,
        total_students=total_students,
        total_votes=total_votes,
    )


@app.route("/admin/set-end-time", methods=["POST"])
@admin_required
def set_end_time():
    raw_dt = request.form.get("ends_at", "").strip()
    if not raw_dt:
        flash("Please choose a valid date and time.", "warning")
        return redirect(url_for("admin_panel"))
    try:
        dt = datetime.fromisoformat(raw_dt)
        new_ts = int(dt.timestamp())
        set_election_ends_at(new_ts)
        if new_ts > int(time.time()) and get_election_status() == "closed":
            set_election_status("open")
        flash(f"Election end time updated to {dt.strftime('%Y-%m-%d %H:%M')}.", "success")
    except ValueError:
        flash("Invalid date/time format.", "danger")
    return redirect(url_for("admin_panel"))


@app.route("/admin/extend-time", methods=["POST"])
@admin_required
def extend_time():
    raw_hours = request.form.get("hours", "1").strip()
    try:
        hours = float(raw_hours)
        if hours <= 0 or hours > 720:
            raise ValueError()
        new_ends_at = extend_election_time(hours)
        if new_ends_at > int(time.time()) and get_election_status() == "closed":
            set_election_status("open")
        formatted = datetime.fromtimestamp(new_ends_at).strftime("%Y-%m-%d %H:%M")
        flash(f"Election extended by {hours:g}h. New end: {formatted}.", "success")
    except ValueError:
        flash("Enter hours between 0.5 and 720.", "warning")
    return redirect(url_for("admin_panel"))


@app.route("/admin/add-candidate", methods=["POST"])
@admin_required
def add_candidate():
    name = request.form.get("name", "").strip()
    position = request.form.get("position", "").strip()
    manifesto = request.form.get("manifesto", "").strip()
    roll_no = request.form.get("roll_no", "").strip()
    semester = request.form.get("semester", "").strip()
    photo_filename = ""

    file = request.files.get("photo")
    if file and file.filename and allowed_file(file.filename):
        safe_name = secure_filename(file.filename)
        photo_filename = f"{uuid.uuid4().hex[:8]}_{safe_name}"
        file.save(os.path.join(app.config["UPLOAD_FOLDER"], photo_filename))

    conn = get_db()
    conn.execute(
        """
        INSERT INTO candidates (name, position, manifesto, photo, roll_no, semester)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (name, position, manifesto, photo_filename, roll_no, semester),
    )
    conn.commit()
    conn.close()
    flash("Candidate added.", "success")
    return redirect(url_for("admin_panel"))


@app.route("/admin/edit-candidate/<int:candidate_id>", methods=["POST"])
@admin_required
def edit_candidate(candidate_id):
    name = request.form.get("name", "").strip()
    position = request.form.get("position", "").strip()
    roll_no = request.form.get("roll_no", "").strip()
    semester = request.form.get("semester", "").strip()
    manifesto = request.form.get("manifesto", "").strip()

    conn = get_db()
    existing = conn.execute(
        "SELECT photo FROM candidates WHERE id = ?",
        (candidate_id,),
    ).fetchone()
    if not existing:
        conn.close()
        flash("Candidate not found.", "danger")
        return redirect(url_for("admin_panel"))

    photo_filename = existing["photo"] or ""
    file = request.files.get("photo")
    if file and file.filename and allowed_file(file.filename):
        safe_name = secure_filename(file.filename)
        new_photo = f"{uuid.uuid4().hex[:8]}_{safe_name}"
        file.save(os.path.join(app.config["UPLOAD_FOLDER"], new_photo))
        if photo_filename:
            old_path = os.path.join(app.config["UPLOAD_FOLDER"], photo_filename)
            if os.path.exists(old_path):
                try:
                    os.remove(old_path)
                except OSError:
                    pass
        photo_filename = new_photo

    conn.execute(
        """
        UPDATE candidates
        SET name = ?, position = ?, roll_no = ?, semester = ?, manifesto = ?, photo = ?
        WHERE id = ?
        """,
        (name, position, roll_no, semester, manifesto, photo_filename, candidate_id),
    )
    conn.execute("UPDATE votes SET position = ? WHERE candidate_id = ?", (position, candidate_id))
    conn.commit()
    conn.close()
    flash("Candidate updated.", "success")
    return redirect(url_for("admin_panel"))


@app.route("/admin/delete-candidate/<int:candidate_id>", methods=["POST"])
@admin_required
def delete_candidate(candidate_id):
    conn = get_db()
    row = conn.execute("SELECT photo FROM candidates WHERE id = ?", (candidate_id,)).fetchone()
    conn.execute("DELETE FROM votes WHERE candidate_id = ?", (candidate_id,))
    conn.execute("DELETE FROM candidates WHERE id = ?", (candidate_id,))
    conn.commit()
    conn.close()

    if row and row["photo"]:
        photo_path = os.path.join(app.config["UPLOAD_FOLDER"], row["photo"])
        if os.path.exists(photo_path):
            try:
                os.remove(photo_path)
            except OSError:
                pass

    flash("Candidate deleted.", "info")
    return redirect(url_for("admin_panel"))


@app.route("/admin/status/<new_status>", methods=["POST"])
@admin_required
def update_status(new_status):
    set_election_status(new_status)
    flash(f"Election status changed to {new_status.upper()}.", "info")
    return redirect(url_for("admin_panel"))


@app.route("/admin/reset-votes", methods=["POST"])
@admin_required
def reset_votes():
    confirm_text = request.form.get("confirm_reset", "").strip().upper()
    if confirm_text != "RESET":
        flash('Type "RESET" in the confirmation box to clear all votes.', "warning")
        return redirect(url_for("admin_panel"))

    conn = get_db()
    deleted_count = conn.execute("SELECT COUNT(*) AS cnt FROM votes").fetchone()["cnt"]
    conn.execute("DELETE FROM votes")
    conn.commit()
    conn.close()

    flash(f"All votes reset ({deleted_count} records removed).", "info")
    return redirect(url_for("admin_panel"))


@app.route("/results")
def results():
    settings = sync_election_expiry()
    conn = get_db()
    rows = conn.execute(
        """
        SELECT
            c.id,
            c.name,
            c.position,
            c.photo,
            c.roll_no,
            c.semester,
            COUNT(v.id) AS votes
        FROM candidates c
        LEFT JOIN votes v ON v.candidate_id = c.id
        GROUP BY c.id, c.name, c.position, c.photo, c.roll_no, c.semester
        ORDER BY c.position, votes DESC, c.name ASC
        """
    ).fetchall()
    conn.close()

    candidate_names = [f"{r['name']} ({r['position']})" for r in rows]
    vote_counts = [r["votes"] for r in rows]
    total_votes = sum(vote_counts)

    return render_template(
        "results.html",
        status=settings["status"],
        results=rows,
        candidate_names=candidate_names,
        vote_counts=vote_counts,
        total_votes=total_votes,
    )


@app.route("/results/export.csv")
def export_results_csv():
    conn = get_db()
    rows = conn.execute(
        """
        SELECT
            c.name,
            c.position,
            c.roll_no,
            c.semester,
            COUNT(v.id) AS votes
        FROM candidates c
        LEFT JOIN votes v ON v.candidate_id = c.id
        GROUP BY c.id, c.name, c.position, c.roll_no, c.semester
        ORDER BY c.position, votes DESC, c.name ASC
        """
    ).fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Name", "Position", "Roll No", "Semester", "Votes"])
    for r in rows:
        writer.writerow([r["name"], r["position"], r["roll_no"], r["semester"], r["votes"]])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=election_results.csv"},
    )


@app.route("/verify-receipt", methods=["GET", "POST"])
def verify_receipt():
    receipt_code = ""
    record = None
    searched = False

    if request.method == "POST":
        searched = True
        receipt_code = request.form.get("receipt_code", "").strip().upper()
        if receipt_code:
            conn = get_db()
            record = conn.execute(
                "SELECT position, receipt_code FROM votes WHERE receipt_code = ?",
                (receipt_code,),
            ).fetchone()
            conn.close()

    return render_template(
        "verify_receipt.html",
        receipt_code=receipt_code,
        record=record,
        searched=searched,
    )


if __name__ == "__main__":
    app.run(debug=True)