import csv
import io
import sqlite3

from pathlib import Path
import flask

import os
from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, session, make_response, Response
)
try:
    from importlib import import_module

    CSRFProtect = import_module("flask_wtf.csrf").CSRFProtect
except ImportError:
    import hmac
    import secrets

    from flask import abort

    class CSRFProtect:
        """Minimal CSRF protection fallback when Flask-WTF is unavailable."""

        def __init__(self, app):
            @app.before_request
            def validate_csrf_token():
                if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
                    return

                expected = flask.session.get("_csrf_token")
                supplied = request.form.get("csrf_token") or request.headers.get(
                    "X-CSRFToken"
                )
                if not expected or not supplied or not hmac.compare_digest(
                    expected, supplied
                ):
                    abort(400, description="Invalid or missing CSRF token.")

            @app.context_processor
            def inject_csrf_token():
                def csrf_token():
                    if "_csrf_token" not in flask.session:
                        flask.session["_csrf_token"] = secrets.token_urlsafe(32)
                    return flask.session["_csrf_token"]

                return {"csrf_token": csrf_token}
from werkzeug.security import (
    generate_password_hash, check_password_hash
)

from database import get_db, init_db, close_db
from simulation import run_simulation

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get(
    "FLASK_SECRET_KEY",
    "development-secret-change-before-deployment"
)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = (
    os.environ.get("COOKIE_SECURE", "0") == "1"
)

CSRFProtect(app)
app.teardown_appcontext(close_db)

with app.app_context():
    init_db()


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user_id" not in flask.session:
            flask.flash("Please sign in first.", "warning")
            return flask.redirect(flask.url_for("login"))
        return view(*args, **kwargs)
    return wrapper


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or len(name) > 80:
            flask.flash("Enter a valid name.", "danger")
        elif "@" not in email or len(email) > 254:
            flask.flash("Enter a valid email address.", "danger")
        elif len(password) < 8:
            flask.flash("Password must contain at least 8 characters.", "danger")
        else:
            db = get_db()
            try:
                cursor = db.execute(
                    """INSERT INTO users
                    (name, email, password_hash)
                    VALUES (?, ?, ?)""",
                    (
                        name,
                        email,
                        generate_password_hash(password)
                    )
                )
                db.commit()

                flask.session.clear()
                flask.session["user_id"] = cursor.lastrowid
                flask.session["user_name"] = name

                flask.flash("Account created successfully.", "success")
                return flask.redirect(flask.url_for("dashboard"))

            except db.IntegrityError:
                db.rollback()
                flask.flash("This email is already registered.", "danger")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = get_db().execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        if user and check_password_hash(
            user["password_hash"], password
        ):
            flask.session.clear()
            flask.session["user_id"] = user["id"]
            flask.session["user_name"] = user["name"]

            flask.flash("Login successful.", "success")
            return flask.redirect(flask.url_for("dashboard"))

        flask.flash("Incorrect email or password.", "danger")

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    flask.session.clear()
    flask.flash("You have signed out.", "success")
    return flask.redirect(flask.url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()

    simulations = db.execute(
        """SELECT * FROM simulations
        WHERE user_id = ?
        ORDER BY id DESC LIMIT 5""",
        (flask.session["user_id"],)
    ).fetchall()

    count = db.execute(
        """SELECT COUNT(*) AS total FROM simulations
        WHERE user_id = ?""",
        (flask.session["user_id"],)
    ).fetchone()["total"]

    return render_template(
        "dashboard.html",
        simulations=simulations,
        simulation_count=count
    )


@app.route("/simulate", methods=["POST"])
@login_required
def simulate():
    event = request.form.get("event", "").strip()

    if event not in {
        "normal", "budget_cut", "demand_surge",
        "server_outage", "competitor"
    }:
        flask.flash("Choose a valid scenario.", "danger")
        return flask.redirect(flask.url_for("dashboard"))

    result = run_simulation(event)
    db = get_db()

    cursor = db.execute(
        """INSERT INTO simulations
        (user_id, event, event_label, created_at,
         budget, revenue, expenses, profit, strategy)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            flask.session["user_id"],
            result["event"],
            result["event_label"],
            datetime.now().astimezone().strftime(
                "%Y-%m-%d %H:%M:%S %Z"
            ),
            result["budget"],
            result["revenue"],
            result["expenses"],
            result["profit"],
            result["strategy"]
        )
    )

    simulation_id = cursor.lastrowid

    for agent, decision, rationale in result["recommendations"]:
        db.execute(
            """INSERT INTO recommendations
            (simulation_id, agent, decision, rationale)
            VALUES (?, ?, ?, ?)""",
            (simulation_id, agent, decision, rationale)
        )

    db.commit()

    return flask.redirect(
        flask.url_for("simulation_detail", simulation_id=simulation_id)
    )


@app.route("/history")
@login_required
def history():
    simulations = get_db().execute(
        """SELECT * FROM simulations
        WHERE user_id = ?
        ORDER BY id DESC""",
        (flask.session["user_id"],)
    ).fetchall()

    return render_template(
        "history.html", simulations=simulations
    )


@app.route("/simulation/<int:simulation_id>")
@login_required
def simulation_detail(simulation_id):
    db = get_db()

    result = db.execute(
        """SELECT * FROM simulations
        WHERE id = ? AND user_id = ?""",
        (simulation_id, flask.session["user_id"])
    ).fetchone()

    if result is None:
        flask.flash("Simulation not found.", "warning")
        return flask.redirect(flask.url_for("history"))

    recommendations = db.execute(
        """SELECT * FROM recommendations
        WHERE simulation_id = ?
        ORDER BY id""",
        (simulation_id,)
    ).fetchall()

    return render_template(
        "simulation_detail.html",
        result=result,
        recommendations=recommendations
    )

@app.route("/export/csv", methods=["GET"])
def export_csv():

    # Check whether the user is logged in.
    user_id = session.get("user_id")

    if not user_id:
        flash("Please sign in to export your reports.", "error")
        return redirect(url_for("login"))

    # Open the existing SQLite database.
    db_path = Path(__file__).with_name("agentsphere.db")

    try:
        with sqlite3.connect(db_path) as conn:

            conn.row_factory = sqlite3.Row

            # Export only this user's simulation records.
            rows = conn.execute(
                """
                SELECT
                    id,
                    event,
                    event_label,
                    created_at,
                    budget,
                    revenue,
                    expenses,
                    profit,
                    strategy
                FROM simulations
                WHERE user_id = ?
                ORDER BY created_at DESC
                """,
                (user_id,)
            ).fetchall()

    except sqlite3.Error:
        app.logger.exception("CSV export failed")
        return "Unable to export reports. Check the server logs.", 500

    # Build the CSV file in memory.
    output = io.StringIO(newline="")

    columns = [
        "id",
        "event",
        "event_label",
        "created_at",
        "budget",
        "revenue",
        "expenses",
        "profit",
        "strategy"
    ]

    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()

    for row in rows:
        writer.writerow(dict(row))

    # Return a downloadable CSV file.
    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={
            "Content-Disposition":
                'attachment; filename="agentsphere_simulations.csv"'
        }
    )

@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    db = get_db()

    if request.method == "POST":
        name = request.form.get("name", "").strip()

        if not name or len(name) > 80:
            flask.flash("Enter a name between 1 and 80 characters.", "danger")
        else:
            db.execute(
                "UPDATE users SET name = ? WHERE id = ?",
                (name, flask.session["user_id"])
            )
            db.commit()

            flask.session["user_name"] = name
            flask.flash("Settings updated.", "success")
            return flask.redirect(flask.url_for("settings"))

    user = db.execute(
        "SELECT name, email FROM users WHERE id = ?",
        (flask.session["user_id"],)
    ).fetchone()

    return render_template("settings.html", user=user)


if __name__ == "__main__":
    app.run(debug=True)
 