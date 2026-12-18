import os
from functools import wraps
from pathlib import Path
from flask import Flask, flash, redirect, render_template, request, session, url_for
from database import (
    add_candidate,
    authenticate_student,
    cast_student_votes,
    delete_candidate,
    get_all_candidates,
    get_candidates_by_position,
    get_results_summary,
    get_student_by_id,
    get_student_voting_record,
    init_db,
    register_student,
    reset_election_votes,
)

BASE_DIR = Path(__file__).resolve().parent

app = Flask(
    __name__,
    template_folder=str(BASE_DIR / "templates"),
    static_folder=str(BASE_DIR / "static"),
)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-society-election-secret-key")
ADMIN_PASSCODE = os.environ.get("ELECTION_ADMIN_PASSCODE", "admin123")

ELECTION_META = {
    "title": "Annual Student Society Officer Election",
    "cycle": "Academic Session 2026–2027",
    "rule": "One Student, One Vote per Position",
    "status": "Open for Registered Students",
}

init_db()


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        student_id = session.get("student_id")
        if not student_id or not get_student_by_id(student_id):
            session.pop("student_id", None)
            flash("Please log in with your Student account to access the Student Dashboard.", "error")
            return redirect(url_for("login", next=request.path))
        return view_func(*args, **kwargs)

    return wrapped


@app.route("/")
def index():
    if session.get("student_id"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        ok, message = register_student(
            full_name=request.form.get("full_name", ""),
            student_id=request.form.get("student_id", ""),
            email=request.form.get("email", ""),
            department=request.form.get("department", ""),
            password=request.form.get("password", ""),
        )
        if ok:
            flash(message, "success")
            return redirect(url_for("login"))
        flash(message, "error")
        return redirect(url_for("register"))

    return render_template("auth.html", mode="register", election=ELECTION_META)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        ok, message, student = authenticate_student(
            identifier=request.form.get("identifier", ""),
            password=request.form.get("password", ""),
        )
        if ok and student:
            session["student_id"] = student["student_id"]
            flash(message, "success")
            next_url = request.form.get("next") or url_for("dashboard")
            return redirect(next_url)

        flash(message, "error")
        return redirect(url_for("login"))

    next_url = request.args.get("next", "")
    return render_template("auth.html", mode="login", election=ELECTION_META, next_url=next_url)


@app.route("/logout", methods=["POST"])
def logout():
    session.pop("student_id", None)
    flash("You have been logged out of your Student account.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    student = get_student_by_id(session["student_id"])
    grouped_candidates = get_candidates_by_position()
    voting_record = get_student_voting_record(student["student_id"])

    return render_template(
        "dashboard.html",
        student=student,
        election=ELECTION_META,
        positions=grouped_candidates,
        voted_map=voting_record["voted_map"],
        voted_positions=voting_record["voted_positions"],
        receipts=voting_record["receipts"],
    )


@app.route("/vote", methods=["POST"])
@login_required
def submit_vote():
    student = get_student_by_id(session["student_id"])
    grouped_candidates = get_candidates_by_position()
    voting_record = get_student_voting_record(student["student_id"])
    already_voted = set(voting_record["voted_positions"])

    selections: dict[str, int] = {}
    for position in grouped_candidates.keys():
        if position in already_voted:
            continue
        raw_val = request.form.get(f"position_{position}")
        if raw_val:
            try:
                selections[position] = int(raw_val)
            except ValueError:
                flash("Invalid candidate selection detected.", "error")
                return redirect(url_for("dashboard"))

    ok, message = cast_student_votes(student["student_id"], selections)
    flash(message, "success" if ok else "error")
    return redirect(url_for("dashboard"))


@app.route("/results")
def results():
    summary = get_results_summary()
    return render_template(
        "results.html",
        summary=summary,
        election=ELECTION_META,
        logged_in_student=session.get("student_id"),
    )


@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST":
        action = request.form.get("action", "")

        if action == "login":
            passcode = request.form.get("passcode", "").strip()
            if passcode == ADMIN_PASSCODE:
                session["is_admin"] = True
                flash("Admin session unlocked.", "success")
            else:
                flash("Incorrect admin passcode.", "error")
            return redirect(url_for("admin"))

        if not session.get("is_admin"):
            flash("Please unlock the admin panel first.", "error")
            return redirect(url_for("admin"))

        if action == "logout":
            session.pop("is_admin", None)
            flash("Admin session locked.", "success")
            return redirect(url_for("admin"))

        if action == "add_candidate":
            ok, msg = add_candidate(
                request.form.get("position", ""),
                request.form.get("name", ""),
                request.form.get("department", ""),
                request.form.get("manifesto", ""),
            )
            flash(msg, "success" if ok else "error")
            return redirect(url_for("admin"))

        if action == "delete_candidate":
            raw_id = request.form.get("candidate_id", "")
            try:
                ok, msg = delete_candidate(int(raw_id))
                flash(msg, "success" if ok else "error")
            except ValueError:
                flash("Invalid candidate ID.", "error")
            return redirect(url_for("admin"))

        if action == "reset_votes":
            msg = reset_election_votes()
            flash(msg, "success")
            return redirect(url_for("admin"))

    candidates = get_all_candidates() if session.get("is_admin") else []
    summary = get_results_summary() if session.get("is_admin") else None
    return render_template(
        "admin.html",
        is_admin=bool(session.get("is_admin")),
        candidates=candidates,
        summary=summary,
    )


if __name__ == "__main__":
    app.run(debug=True)