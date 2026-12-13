
import csv
import io
import os
import sqlite3
from datetime import datetime
from functools import wraps
from importlib import import_module
from secrets import token_urlsafe
from hmac import compare_digest

import flask
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session,
    Response,
    jsonify
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from config import (
    get_secret_key,
    save_env_keys,
    save_firebase_credentials,
    clear_firebase_credentials
)
from database import get_db, init_db, close_db
from modules.ai_providers import ask_ai, get_ai_provider_status
from modules.chatbot import answer_business_question
from modules.business_analytics import (
    get_simulation_summary,
    get_chatbot_business_context
)
from modules.deadline_prediction import (
    get_starter_projects,
    predict_project_delay,
    analyze_deadline_with_ai
)
from modules.employee_service import (
    predict_attrition_risk,
    get_workforce_benchmarks,
    analyze_workforce_with_ai
)
from modules.expense_calculator import (
    calculate_finances,
    analyze_finances_with_ai
)
from modules import firebase_service
from simulation import run_simulation


# --------------------------------------------------
# 1. CREATE FLASK APPLICATION
# --------------------------------------------------

app = Flask(__name__)

app.config["SECRET_KEY"] = get_secret_key()

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = (
    os.environ.get("COOKIE_SECURE", "0") == "1"
)


# --------------------------------------------------
# 2. CSRF PROTECTION
# --------------------------------------------------

try:
    CSRFProtect = import_module(
        "flask_wtf.csrf"
    ).CSRFProtect

    csrf = CSRFProtect(app)

except ImportError:

    class CSRFProtectFallback:

        def __init__(self, application):

            @application.before_request
            def validate_csrf():

                if request.method not in {
                    "POST", "PUT", "PATCH", "DELETE"
                }:
                    return

                expected = session.get("_csrf_token")

                json_data = (
                    request.get_json(silent=True)
                    if request.is_json else {}
                ) or {}

                supplied = (
                    request.form.get("csrf_token")
                    or request.headers.get("X-CSRFToken")
                    or json_data.get("csrf_token")
                )

                if (
                    not expected
                    or not supplied
                    or not compare_digest(expected, supplied)
                ):
                    from werkzeug.exceptions import BadRequest

                    raise BadRequest(
                        description="Invalid or missing CSRF token."
                    )

            @application.context_processor
            def inject_csrf_token():

                def csrf_token():

                    if "_csrf_token" not in session:
                        session["_csrf_token"] = token_urlsafe(32)

                    return session["_csrf_token"]

                return {"csrf_token": csrf_token}

    csrf = CSRFProtectFallback(app)


# --------------------------------------------------
# 3. DATABASE CONFIGURATION
# --------------------------------------------------

app.teardown_appcontext(close_db)

with app.app_context():
    init_db()


# --------------------------------------------------
# 4. LOGIN REQUIRED DECORATOR
# --------------------------------------------------

def login_required(view):

    @wraps(view)
    def wrapper(*args, **kwargs):

        if not session.get("user_id"):
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))

        return view(*args, **kwargs)

    return wrapper


# --------------------------------------------------
# 5. HOME PAGE
# --------------------------------------------------

@app.route("/")
def index():

    return render_template("index.html")


# --------------------------------------------------
# 6. USER REGISTRATION
# --------------------------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or len(name) > 80:

            flash("Enter a valid name.", "danger")

        elif (
            "@" not in email
            or len(email) > 254
            or not email
        ):

            flash("Enter a valid email address.", "danger")

        elif len(password) < 8:

            flash(
                "Password must contain at least 8 characters.",
                "danger"
            )

        else:

            db = get_db()

            try:

                cursor = db.execute(
                    """
                    INSERT INTO users
                    (name, email, password_hash)
                    VALUES (?, ?, ?)
                    """,
                    (
                        name,
                        email,
                        generate_password_hash(password)
                    )
                )

                db.commit()

                session.clear()
                session["user_id"] = cursor.lastrowid
                session["user_name"] = name

                flash(
                    "Account created successfully.",
                    "success"
                )

                return redirect(url_for("dashboard"))

            except sqlite3.IntegrityError:

                db.rollback()

                flash(
                    "This email is already registered.",
                    "danger"
                )

    return render_template("register.html")


# --------------------------------------------------
# 7. USER LOGIN
# --------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get("password", "")

        user = get_db().execute(
            """
            SELECT *
            FROM users
            WHERE email = ?
            """,
            (email,)
        ).fetchone()

        if user and check_password_hash(
            user["password_hash"],
            password
        ):

            session.clear()

            session["user_id"] = user["id"]
            session["user_name"] = user["name"]

            flash("Login successful.", "success")

            return redirect(url_for("dashboard"))

        flash(
            "Incorrect email or password.",
            "danger"
        )

    return render_template("login.html")


# --------------------------------------------------
# 8. USER LOGOUT
# --------------------------------------------------

@app.route("/logout", methods=["POST"])
@login_required
def logout():

    session.clear()

    flash("You have signed out.", "success")

    return redirect(url_for("index"))


# --------------------------------------------------
# 9. MAIN DASHBOARD
# --------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():

    db = get_db()
    user_id = session["user_id"]

    simulations = db.execute(
        """
        SELECT *
        FROM simulations
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 5
        """,
        (user_id,)
    ).fetchall()

    metrics = get_simulation_summary(db, user_id)

    project_count = db.execute(
        "SELECT COUNT(*) AS total FROM projects WHERE user_id = ?",
        (user_id,)
    ).fetchone()["total"]

    employee_count = db.execute(
        "SELECT COUNT(*) AS total FROM employees WHERE user_id = ?",
        (user_id,)
    ).fetchone()["total"]

    return render_template(
        "dashboard.html",
        metrics=metrics,
        simulations=simulations,
        simulation_count=metrics["total_simulations"],
        project_count=project_count,
        employee_count=employee_count,
        firebase_status=firebase_service.get_firebase_status(),
        ai_status=get_ai_provider_status()
    )


# Dashboard compatibility endpoint
app.add_url_rule(
    "/dashboard",
    endpoint="dashboard_legacy",
    view_func=dashboard
)

# --------------------------------------------------
# 10. BUSINESS SIMULATION
# --------------------------------------------------

@app.route("/simulate", methods=["POST"])
@login_required
def simulate():

    event = request.form.get(
        "event", ""
    ).strip()

    allowed_events = {
        "normal",
        "budget_cut",
        "demand_surge",
        "server_outage",
        "competitor"
    }

    if event not in allowed_events:

        flash("Choose a valid scenario.", "danger")

        return redirect(url_for("dashboard"))

    result = run_simulation(event)

    db = get_db()

    try:

        cursor = db.execute(
            """
            INSERT INTO simulations
            (
                user_id,
                event,
                event_label,
                created_at,
                budget,
                revenue,
                expenses,
                profit,
                strategy
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session["user_id"],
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
                """
                INSERT INTO recommendations
                (
                    simulation_id,
                    agent,
                    decision,
                    rationale
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    simulation_id,
                    agent,
                    decision,
                    rationale
                )
            )

        db.commit()

        firebase_service.sync_record(
            "simulations",
            session["user_id"],
            simulation_id,
            {
                "id": simulation_id,
                "event": result["event"],
                "event_label": result["event_label"],
                "budget": result["budget"],
                "revenue": result["revenue"],
                "expenses": result["expenses"],
                "profit": result["profit"],
                "strategy": result["strategy"],
            },
        )

    except (sqlite3.Error, KeyError, TypeError):

        db.rollback()

        app.logger.exception("Simulation failed")

        flash(
            "Unable to complete the simulation.",
            "danger"
        )

        return redirect(url_for("dashboard"))

    return redirect(
        url_for(
            "simulation_detail",
            simulation_id=simulation_id
        )
    )


# --------------------------------------------------
# 11. SIMULATION HISTORY
# --------------------------------------------------

@app.route("/history")
@login_required
def history():

    simulations = get_db().execute(
        """
        SELECT *
        FROM simulations
        WHERE user_id = ?
        ORDER BY id DESC
        """,
        (session["user_id"],)
    ).fetchall()

    return render_template(
        "history.html",
        simulations=simulations
    )


# --------------------------------------------------
# 12. SIMULATION DETAILS
# --------------------------------------------------

@app.route("/simulation/<int:simulation_id>")
@login_required
def simulation_detail(simulation_id):

    db = get_db()

    result = db.execute(
        """
        SELECT *
        FROM simulations
        WHERE id = ? AND user_id = ?
        """,
        (simulation_id, session["user_id"])
    ).fetchone()

    if result is None:

        flash("Simulation not found.", "warning")

        return redirect(url_for("history"))

    recommendations = db.execute(
        """
        SELECT *
        FROM recommendations
        WHERE simulation_id = ?
        ORDER BY id
        """,
        (simulation_id,)
    ).fetchall()

    return render_template(
        "simulation_detail.html",
        result=result,
        recommendations=recommendations,
        ai_status=get_ai_provider_status()
    )


@app.route("/api/simulation/<int:simulation_id>/ai-insight", methods=["POST"])
@login_required
def simulation_ai_insight(simulation_id):

    db = get_db()
    user_id = session["user_id"]

    sim = db.execute(
        "SELECT * FROM simulations WHERE id = ? AND user_id = ?",
        (simulation_id, user_id)
    ).fetchone()

    if sim is None:
        return jsonify({"success": False, "message": "Simulation not found."}), 404

    recs = db.execute(
        "SELECT agent, decision, rationale FROM recommendations WHERE simulation_id = ?",
        (simulation_id,)
    ).fetchall()

    data = request.get_json(silent=True) or {}
    provider = data.get("provider", "auto")

    prompt = (
        f"Provide an executive AI strategic review for this business simulation:\n"
        f"Scenario: {sim['event_label']} ({sim['created_at']})\n"
        f"Budget: ₹{sim['budget']:,.2f}, Revenue: ₹{sim['revenue']:,.2f}, "
        f"Expenses: ₹{sim['expenses']:,.2f}, Profit: ₹{sim['profit']:,.2f}\n"
        f"CEO Strategy: {sim['strategy']}\n"
        f"Department Decisions: {[dict(r) for r in recs]}\n\n"
        "Give 3 actionable next steps and key financial risks to watch."
    )

    res = ask_ai(prompt, provider=provider if isinstance(provider, str) else "auto")
    status_code = 200 if res.get("success") else 503
    return jsonify(res), status_code


# --------------------------------------------------
# 13. CSV REPORT EXPORT
# --------------------------------------------------

@app.route("/export/csv")
@login_required
def export_csv():

    user_id = session["user_id"]

    try:

        rows = get_db().execute(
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

        return (
            "Unable to export reports. Check server logs.",
            500
        )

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

    writer = csv.DictWriter(
        output,
        fieldnames=columns
    )

    writer.writeheader()

    for row in rows:
        writer.writerow(dict(row))

    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={
            "Content-Disposition":
            'attachment; filename="agentsphere_simulations.csv"'
        }
    )


# --------------------------------------------------
# 14. EXPENSE CALCULATOR PAGE
# --------------------------------------------------

@app.route("/expenses")
@login_required
def expenses_page():

    return render_template(
        "expenses.html",
        ai_status=get_ai_provider_status()
    )


# --------------------------------------------------
# 15. EXPENSE CALCULATOR API
# --------------------------------------------------

@app.route(
    "/api/calculate-expenses",
    methods=["POST"]
)
@login_required
def calculate_expenses_api():

    data = request.get_json(silent=True) or {}

    try:

        revenue = float(data.get("revenue", 0) or 0)
        expenses = float(data.get("expenses", 0) or 0)
        breakdown = data.get("breakdown")
        notes = data.get("notes", "")
        provider = data.get("provider", "auto")
        include_ai = bool(data.get("include_ai", True))

        if (
            revenue < 0
            or expenses < 0
            or not all(map(
                lambda value: value < float("inf"),
                [revenue, expenses]
            ))
        ):
            raise ValueError

        result = calculate_finances(
            revenue,
            expenses,
            breakdown=breakdown
        )

        ai_analysis = None
        if include_ai:
            ai_analysis = analyze_finances_with_ai(
                result,
                notes=notes if isinstance(notes, str) else "",
                provider=provider if isinstance(provider, str) else "auto"
            )

        db = get_db()
        user_id = session["user_id"]
        ai_prov = (ai_analysis or {}).get("provider") or ""
        ai_text = (ai_analysis or {}).get("insights") or ""
        cursor = db.execute(
            """
            INSERT INTO expense_records
            (user_id, revenue, expenses, profit_or_loss, profit_margin, status, notes, ai_provider, ai_insights)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                result["revenue"],
                result["expenses"],
                result["profit_or_loss"],
                result["profit_margin"],
                result["status"],
                notes if isinstance(notes, str) else "",
                ai_prov,
                ai_text,
            )
        )
        db.commit()
        expense_id = cursor.lastrowid
        firebase_service.sync_record(
            "expenses",
            user_id,
            expense_id,
            {
                "id": expense_id,
                "revenue": result["revenue"],
                "expenses": result["expenses"],
                "profit_or_loss": result["profit_or_loss"],
                "profit_margin": result["profit_margin"],
                "status": result["status"],
                "notes": notes if isinstance(notes, str) else "",
                "ai_provider": ai_prov,
                "ai_insights": ai_text,
            },
        )

        return jsonify({
            "success": True,
            "result": result,
            "ai_analysis": ai_analysis
        })

    except (ValueError, TypeError, OverflowError) as error:

        return jsonify({
            "success": False,
            "message": str(error) if str(error) else "Enter valid non-negative financial values."
        }), 400


# --------------------------------------------------
# 16. AI BUSINESS CHATBOT PAGE
# --------------------------------------------------

@app.route("/chatbot")
@login_required
def chatbot_page():

    return render_template(
        "chatbot.html",
        ai_status=get_ai_provider_status()
    )


# --------------------------------------------------
# 17. AI BUSINESS CHATBOT API
# --------------------------------------------------

@app.route(
    "/api/business-chat",
    methods=["POST"]
)
@login_required
def business_chat():

    data = request.get_json(silent=True) or {}

    question = data.get("message", "")
    provider = data.get("provider", "auto")

    if not isinstance(question, str):

        return jsonify({
            "success": False,
            "answer": "Please enter a valid question."
        }), 400

    question = question.strip()

    if not question:

        return jsonify({
            "success": False,
            "answer": "Please enter your question."
        }), 400

    try:

        connection = get_db()

        business_data = get_chatbot_business_context(
            connection,
            session["user_id"]
        )

        result = answer_business_question(
            question,
            business_data,
            provider=provider if isinstance(provider, str) else "auto"
        )

        if not result.get("success"):

            return jsonify(result), 503

        return jsonify({
            "success": True,
            "answer": result["answer"],
            "provider": result.get("provider", "AI")
        })

    except Exception:

        app.logger.exception("Business chatbot failed")

        return jsonify({
            "success": False,
            "answer": "The chatbot is temporarily unavailable."
        }), 500


# --------------------------------------------------
# 18. ACCOUNT SETTINGS
# --------------------------------------------------

@app.route(
    "/settings",
    methods=["GET", "POST"]
)
@login_required
def settings():

    db = get_db()
    user_id = session["user_id"]

    if request.method == "POST":

        action = request.form.get("action", "profile").strip()

        if action == "api_keys":
            gemini_key = request.form.get("gemini_api_key", "").strip()
            grok_key = request.form.get("grok_api_key", "").strip()
            clear_gemini = request.form.get("clear_gemini") == "1"
            clear_grok = request.form.get("clear_grok") == "1"

            save_env_keys(
                gemini_key="" if clear_gemini else (gemini_key or None),
                grok_key="" if clear_grok else (grok_key or None),
            )

            flash("AI API key settings saved.", "success")
            return redirect(url_for("settings"))

        if action == "firebase_connect":
            raw_json = request.form.get("firebase_json", "").strip()
            uploaded_file = request.files.get("firebase_file")
            if uploaded_file and uploaded_file.filename:
                raw_json = uploaded_file.read().decode("utf-8", errors="replace").strip()

            if not raw_json:
                flash("Upload a Firebase service account JSON file or paste its JSON contents.", "danger")
                return redirect(url_for("settings"))

            try:
                project_id = save_firebase_credentials(raw_json)
                firebase_service.reset_firebase_client()
                firebase_service.test_firebase_connection()
                counts = firebase_service.sync_all_user_data(db, user_id)
                flash(
                    f"Connected to Firebase project '{project_id}' and synced "
                    f"{counts['projects']} projects, {counts['employees']} employees, "
                    f"{counts['simulations']} simulations, {counts['expenses']} expense records.",
                    "success",
                )
            except Exception as error:
                flash(f"Firebase setup failed: {error}", "danger")
            return redirect(url_for("settings"))

        if action == "firebase_sync":
            try:
                firebase_service.test_firebase_connection()
                counts = firebase_service.sync_all_user_data(db, user_id)
                flash(
                    f"Synced to Firebase Cloud: {counts['projects']} projects, "
                    f"{counts['employees']} employees, {counts['simulations']} simulations, "
                    f"{counts['expenses']} expense records.",
                    "success",
                )
            except Exception as error:
                flash(f"Firebase sync failed: {error}", "danger")
            return redirect(url_for("settings"))

        if action == "firebase_clear":
            clear_firebase_credentials()
            firebase_service.reset_firebase_client()
            flash("Firebase Cloud connection removed. Local SQLite storage remains active.", "warning")
            return redirect(url_for("settings"))

        name = request.form.get(
            "name", ""
        ).strip()

        if not name or len(name) > 80:

            flash(
                "Enter a name between 1 and 80 characters.",
                "danger"
            )

        else:

            db.execute(
                """
                UPDATE users
                SET name = ?
                WHERE id = ?
                """,
                (name, user_id)
            )

            db.commit()

            session["user_name"] = name

            flash("Settings updated.", "success")

            return redirect(url_for("settings"))

    user = db.execute(
        """
        SELECT name, email
        FROM users
        WHERE id = ?
        """,
        (user_id,)
    ).fetchone()

    if user is None:
        session.clear()
        flash("Session expired. Please sign in again.", "warning")
        return redirect(url_for("login"))

    return render_template(
        "settings.html",
        user=user,
        ai_status=get_ai_provider_status(),
        firebase_status=firebase_service.get_firebase_status()
    )


# --------------------------------------------------
# 19. MODULE PLACEHOLDER PAGES
# --------------------------------------------------

@app.route("/module/<module_name>")
@login_required
def module_placeholder(module_name):

    allowed_modules = {
        "projects": "Project Management",
        "deadline-prediction": "AI Deadline Prediction",
        "finance": "Finance Management",
        "employees": "Employee Management"
    }

    title = allowed_modules.get(module_name)

    if not title:
        return "Page not found", 404

    return render_template(
        "module_placeholder.html",
        title=title
    )


# --------------------------------------------------
# 20. MODULE NAVIGATION
# --------------------------------------------------

def _seed_user_projects_if_empty(db, user_id):
    """Populate initial sample projects for a user if their project list is empty."""
    count = db.execute(
        "SELECT COUNT(*) AS total FROM projects WHERE user_id = ?",
        (user_id,)
    ).fetchone()["total"]
    if count > 0:
        return

    for item in get_starter_projects(limit=5):
        cursor = db.execute(
            """
            INSERT INTO projects (
                user_id, project_code, name, status, planned_days, days_elapsed,
                progress_percent, workload_percent, team_size, complexity_score,
                predicted_delay_days
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                item["project_code"],
                item["name"],
                item["status"],
                item["planned_days"],
                item["days_elapsed"],
                item["progress_percent"],
                item["workload_percent"],
                item["team_size"],
                item["complexity_score"],
                item["predicted_delay_days"],
            )
        )
        project_id = cursor.lastrowid
        firebase_service.sync_record("projects", user_id, project_id, {"id": project_id, **item})

    db.commit()


@app.route("/projects")
@login_required
def projects():

    db = get_db()
    user_id = session["user_id"]
    _seed_user_projects_if_empty(db, user_id)

    project_rows = db.execute(
        "SELECT * FROM projects WHERE user_id = ? ORDER BY id DESC",
        (user_id,)
    ).fetchall()

    return render_template(
        "projects.html",
        projects=project_rows,
        firebase_status=firebase_service.get_firebase_status(),
        ai_status=get_ai_provider_status()
    )


@app.route("/projects/add", methods=["POST"])
@login_required
def add_project():

    db = get_db()
    user_id = session["user_id"]

    name = request.form.get("name", "").strip()
    status = request.form.get("status", "In Progress").strip() or "In Progress"

    try:
        planned_days = int(request.form.get("planned_days", 30))
        days_elapsed = int(request.form.get("days_elapsed", 0))
        progress_percent = int(request.form.get("progress_percent", 0))
        workload_percent = int(request.form.get("workload_percent", 60))
        team_size = int(request.form.get("team_size", 4))
        complexity_score = int(request.form.get("complexity_score", 3))

        if not name or len(name) > 120:
            raise ValueError("Enter a project name between 1 and 120 characters.")

        pred = predict_project_delay(
            planned_days,
            days_elapsed,
            progress_percent,
            workload_percent,
            team_size,
            complexity_score
        )
    except ValueError as error:
        flash(str(error), "danger")
        return redirect(url_for("projects"))

    existing_total = db.execute(
        "SELECT COUNT(*) AS total FROM projects WHERE user_id = ?",
        (user_id,)
    ).fetchone()["total"]
    project_code = f"PRJ{existing_total + 1:03d}"

    cursor = db.execute(
        """
        INSERT INTO projects (
            user_id, project_code, name, status, planned_days, days_elapsed,
            progress_percent, workload_percent, team_size, complexity_score,
            predicted_delay_days
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            project_code,
            name,
            status,
            planned_days,
            days_elapsed,
            progress_percent,
            workload_percent,
            team_size,
            complexity_score,
            pred["predicted_delay_days"],
        )
    )
    db.commit()
    project_id = cursor.lastrowid

    synced = firebase_service.sync_record(
        "projects",
        user_id,
        project_id,
        {
            "id": project_id,
            "project_code": project_code,
            "name": name,
            "status": status,
            "planned_days": planned_days,
            "days_elapsed": days_elapsed,
            "progress_percent": progress_percent,
            "workload_percent": workload_percent,
            "team_size": team_size,
            "complexity_score": complexity_score,
            "predicted_delay_days": pred["predicted_delay_days"],
        },
    )

    cloud_note = " & synced to Firebase Cloud." if synced else " (saved locally)."
    flash(
        f"Project '{name}' added with AI delay prediction: {pred['predicted_delay_days']} days ({pred['risk_level']} risk){cloud_note}",
        "success",
    )
    return redirect(url_for("projects"))


@app.route("/projects/<int:project_id>/delete", methods=["POST"])
@login_required
def delete_project(project_id):

    db = get_db()
    user_id = session["user_id"]
    db.execute(
        "DELETE FROM projects WHERE id = ? AND user_id = ?",
        (project_id, user_id)
    )
    db.commit()
    firebase_service.delete_record("projects", user_id, project_id)
    flash("Project removed.", "success")
    return redirect(url_for("projects"))


@app.route("/api/projects/<int:project_id>/ai-review", methods=["POST"])
@login_required
def project_ai_review(project_id):

    db = get_db()
    user_id = session["user_id"]
    row = db.execute(
        "SELECT * FROM projects WHERE id = ? AND user_id = ?",
        (project_id, user_id)
    ).fetchone()

    if row is None:
        return jsonify({"success": False, "message": "Project not found."}), 404

    data = request.get_json(silent=True) or {}
    provider = data.get("provider", "auto")

    pred = predict_project_delay(
        row["planned_days"],
        row["days_elapsed"],
        row["progress_percent"],
        row["workload_percent"],
        row["team_size"],
        row["complexity_score"],
    )
    ai_res = analyze_deadline_with_ai(dict(row), pred, provider=provider)
    if ai_res.get("available"):
        db.execute(
            "UPDATE projects SET ai_risk_summary = ?, predicted_delay_days = ? WHERE id = ? AND user_id = ?",
            (ai_res["insights"], pred["predicted_delay_days"], project_id, user_id)
        )
        db.commit()
        updated = dict(row)
        updated["ai_risk_summary"] = ai_res["insights"]
        updated["predicted_delay_days"] = pred["predicted_delay_days"]
        firebase_service.sync_record("projects", user_id, project_id, updated)

    return jsonify({"success": True, "prediction": pred, "ai_analysis": ai_res})


@app.route("/deadline-prediction", methods=["GET", "POST"])
@login_required
def deadline_prediction():

    db = get_db()
    user_id = session["user_id"]
    _seed_user_projects_if_empty(db, user_id)

    project_rows = db.execute(
        "SELECT * FROM projects WHERE user_id = ? ORDER BY id DESC",
        (user_id,)
    ).fetchall()

    prediction = None
    ai_analysis = None
    form_values = {
        "project_id": "",
        "project_name": "New Software Initiative",
        "planned_days": 30,
        "days_elapsed": 15,
        "progress_percent": 45,
        "workload_percent": 80,
        "team_size": 4,
        "complexity_score": 4,
        "provider": "auto",
    }

    if request.method == "POST":
        selected_id = request.form.get("project_id", "").strip()
        project_name = request.form.get("project_name", "Custom Project").strip() or "Custom Project"
        provider = request.form.get("provider", "auto").strip()

        try:
            planned_days = int(request.form.get("planned_days", 30))
            days_elapsed = int(request.form.get("days_elapsed", 15))
            progress_percent = int(request.form.get("progress_percent", 50))
            workload_percent = int(request.form.get("workload_percent", 75))
            team_size = int(request.form.get("team_size", 4))
            complexity_score = int(request.form.get("complexity_score", 3))

            form_values.update({
                "project_id": selected_id,
                "project_name": project_name,
                "planned_days": planned_days,
                "days_elapsed": days_elapsed,
                "progress_percent": progress_percent,
                "workload_percent": workload_percent,
                "team_size": team_size,
                "complexity_score": complexity_score,
                "provider": provider,
            })

            prediction = predict_project_delay(
                planned_days,
                days_elapsed,
                progress_percent,
                workload_percent,
                team_size,
                complexity_score,
            )

            ai_analysis = analyze_deadline_with_ai(form_values, prediction, provider=provider)

            if selected_id.isdigit():
                pid = int(selected_id)
                existing = db.execute(
                    "SELECT * FROM projects WHERE id = ? AND user_id = ?",
                    (pid, user_id)
                ).fetchone()
                if existing:
                    db.execute(
                        """
                        UPDATE projects
                        SET planned_days = ?, days_elapsed = ?, progress_percent = ?,
                            workload_percent = ?, team_size = ?, complexity_score = ?,
                            predicted_delay_days = ?, ai_risk_summary = ?
                        WHERE id = ? AND user_id = ?
                        """,
                        (
                            planned_days,
                            days_elapsed,
                            progress_percent,
                            workload_percent,
                            team_size,
                            complexity_score,
                            prediction["predicted_delay_days"],
                            (ai_analysis or {}).get("insights") or existing["ai_risk_summary"],
                            pid,
                            user_id,
                        )
                    )
                    db.commit()
                    updated_row = db.execute(
                        "SELECT * FROM projects WHERE id = ? AND user_id = ?",
                        (pid, user_id)
                    ).fetchone()
                    firebase_service.sync_record("projects", user_id, pid, dict(updated_row))

        except ValueError as error:
            flash(str(error), "danger")

    return render_template(
        "deadline_prediction.html",
        projects=project_rows,
        prediction=prediction,
        ai_analysis=ai_analysis,
        form_values=form_values,
        ai_status=get_ai_provider_status(),
    )


@app.route("/finance")
@login_required
def finance():

    return redirect(url_for("expenses_page"))


@app.route("/employees")
@login_required
def employees():

    db = get_db()
    user_id = session["user_id"]

    employee_rows = db.execute(
        "SELECT * FROM employees WHERE user_id = ? ORDER BY id DESC",
        (user_id,)
    ).fetchall()

    total_payroll = sum(float(e["monthly_salary"]) for e in employee_rows)
    high_risk_count = sum(1 for e in employee_rows if e["attrition_risk"] == "High")
    overtime_count = sum(1 for e in employee_rows if e["overtime"])

    return render_template(
        "employees.html",
        employees=employee_rows,
        total_payroll=total_payroll,
        high_risk_count=high_risk_count,
        overtime_count=overtime_count,
        benchmarks=get_workforce_benchmarks(),
        firebase_status=firebase_service.get_firebase_status(),
        ai_status=get_ai_provider_status(),
    )


@app.route("/employees/add", methods=["POST"])
@login_required
def add_employee():

    db = get_db()
    user_id = session["user_id"]

    name = request.form.get("name", "").strip()
    role = request.form.get("role", "").strip()
    department = request.form.get("department", "Engineering").strip()
    email = request.form.get("email", "").strip().lower()

    try:
        experience_years = float(request.form.get("experience_years", 2))
        satisfaction = int(request.form.get("satisfaction", 4))
        overtime = 1 if request.form.get("overtime") == "1" else 0
        monthly_salary = float(request.form.get("monthly_salary", 50000))

        if not name or len(name) > 80:
            raise ValueError("Enter a valid employee name.")
        if not role or len(role) > 80:
            raise ValueError("Enter a valid role.")
        if experience_years < 0 or monthly_salary < 0:
            raise ValueError("Experience and monthly salary must be non-negative.")

        risk_label, risk_prob = predict_attrition_risk(
            experience_years,
            satisfaction,
            overtime,
            monthly_salary
        )
    except ValueError as error:
        flash(str(error), "danger")
        return redirect(url_for("employees"))

    cursor = db.execute(
        """
        INSERT INTO employees (
            user_id, name, role, department, email, experience_years,
            satisfaction, overtime, monthly_salary, attrition_risk
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            name,
            role,
            department,
            email,
            experience_years,
            satisfaction,
            overtime,
            monthly_salary,
            risk_label,
        )
    )
    db.commit()
    emp_id = cursor.lastrowid

    synced = firebase_service.sync_record(
        "employees",
        user_id,
        emp_id,
        {
            "id": emp_id,
            "name": name,
            "role": role,
            "department": department,
            "email": email,
            "experience_years": experience_years,
            "satisfaction": satisfaction,
            "overtime": overtime,
            "monthly_salary": monthly_salary,
            "attrition_risk": risk_label,
        },
    )

    cloud_note = " & stored in Firebase Cloud." if synced else " (saved locally)."
    flash(
        f"Employee '{name}' added — Attrition risk: {risk_label} ({risk_prob}%){cloud_note}",
        "success",
    )
    return redirect(url_for("employees"))


@app.route("/employees/<int:employee_id>/delete", methods=["POST"])
@login_required
def delete_employee(employee_id):

    db = get_db()
    user_id = session["user_id"]
    db.execute(
        "DELETE FROM employees WHERE id = ? AND user_id = ?",
        (employee_id, user_id)
    )
    db.commit()
    firebase_service.delete_record("employees", user_id, employee_id)
    flash("Employee removed.", "success")
    return redirect(url_for("employees"))


@app.route("/api/employees/ai-analysis", methods=["POST"])
@login_required
def employees_ai_analysis():

    db = get_db()
    user_id = session["user_id"]
    rows = db.execute(
        "SELECT * FROM employees WHERE user_id = ? ORDER BY id DESC",
        (user_id,)
    ).fetchall()

    if not rows:
        return jsonify({
            "success": False,
            "message": "Add at least one employee before running AI workforce analysis."
        }), 400

    data = request.get_json(silent=True) or {}
    provider = data.get("provider", "auto")

    ai_res = analyze_workforce_with_ai([dict(r) for r in rows], provider=provider)
    return jsonify({"success": True, "ai_analysis": ai_res})


@app.route("/simulations")
@login_required
def simulations():

    return redirect(url_for("history"))


# --------------------------------------------------
# 21. RUN FLASK APPLICATION
# --------------------------------------------------

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=os.environ.get("FLASK_DEBUG", "1") == "1"
    )
