# Student Society Election & Results Portal

A web-based voting and live results application built with **Flask**, **SQLite**, and **Jinja2**. Students can register, explore candidate profiles and manifestos, cast one vote per position with receipt tracking, and view live election results.

## Features

- **Student Authentication:** Secure registration and login using hashed passwords (`werkzeug.security`).
- **Candidate Profiles & Manifestos:** Browse candidates grouped by position (`President`, `Vice President`, `General Secretary`) with live search and position filter chips.
- **One Vote Per Position:** Enforced at the database level so each student can vote only once per role.
- **Voting Receipts & History:** Every submitted ballot generates a unique receipt code (`RCP-STUDENTID-XXXX`) stored in SQLite and displayed on the dashboard.
- **Live Results Dashboard:** Displays vote counts, percentage breakdowns, turnout metrics, leading candidates, and tie detection.

## Tech Stack

- **Backend:** Python, Flask
- **Database:** SQLite (`election.db`, auto-initialized on first run)
- **Templating:** Jinja2
- **Frontend:** HTML, CSS, JavaScript

## Project Structure

```text
election web app/
├── app.py              # Flask routes and application entry point
├── database.py         # SQLite schema, auth, voting logic, and seed data
├── static/
│   ├── style.css       # Application styling
│   └── script.js       # Client-side search, filtering, and validation
├── templates/
│   ├── dashboard.html  # Student ballot, receipts, and candidate profiles
│   └── ...             # Login, registration, and live results templates
├── .gitignore          # Excludes venv, cache files, and local election.db
└── README.md
