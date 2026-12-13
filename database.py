
import sqlite3
from pathlib import Path
from flask import g, current_app

# Database file location
BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "agentsphere.db"


def get_db():

    if "db" not in g:

        g.db = sqlite3.connect(
            current_app.config.get("DATABASE", str(DATABASE))
        )

        g.db.row_factory = sqlite3.Row

        # Enable foreign key support
        g.db.execute("PRAGMA foreign_keys = ON")

    return g.db


def close_db(error=None):

    db = g.pop("db", None)

    if db is not None:
        db.close()


def init_db():

    db = get_db()

    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    """)

    # Migrate legacy users table if it used `password` instead of `password_hash`
    user_cols = {
        row["name"]
        for row in db.execute("PRAGMA table_info(users)").fetchall()
    }
    if "password_hash" not in user_cols:
        db.execute(
            "ALTER TABLE users ADD COLUMN password_hash TEXT NOT NULL DEFAULT ''"
        )
        if "password" in user_cols:
            db.execute(
                "UPDATE users SET password_hash = password WHERE password_hash = ''"
            )

    db.execute("""
        CREATE TABLE IF NOT EXISTS simulations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            event TEXT NOT NULL DEFAULT '',
            event_label TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            budget REAL DEFAULT 0,
            revenue REAL DEFAULT 0,
            expenses REAL DEFAULT 0,
            profit REAL DEFAULT 0,
            strategy TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE
        )
    """)

    # Ensure `event` column exists on legacy databases
    sim_cols = {
        row["name"]
        for row in db.execute("PRAGMA table_info(simulations)").fetchall()
    }
    if "event" not in sim_cols:
        db.execute(
            "ALTER TABLE simulations ADD COLUMN event TEXT NOT NULL DEFAULT ''"
        )

    db.execute("""
        CREATE TABLE IF NOT EXISTS recommendations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            simulation_id INTEGER NOT NULL,
            agent TEXT NOT NULL,
            decision TEXT NOT NULL,
            rationale TEXT NOT NULL,
            FOREIGN KEY (simulation_id) REFERENCES simulations(id)
                ON DELETE CASCADE
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            project_code TEXT NOT NULL,
            name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'In Progress',
            planned_days INTEGER NOT NULL DEFAULT 30,
            days_elapsed INTEGER NOT NULL DEFAULT 0,
            progress_percent INTEGER NOT NULL DEFAULT 0,
            workload_percent INTEGER NOT NULL DEFAULT 50,
            team_size INTEGER NOT NULL DEFAULT 4,
            complexity_score INTEGER NOT NULL DEFAULT 3,
            predicted_delay_days REAL DEFAULT 0,
            ai_risk_summary TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            role TEXT NOT NULL,
            department TEXT NOT NULL,
            email TEXT DEFAULT '',
            experience_years REAL NOT NULL DEFAULT 2,
            satisfaction INTEGER NOT NULL DEFAULT 4,
            overtime INTEGER NOT NULL DEFAULT 0,
            monthly_salary REAL NOT NULL DEFAULT 50000,
            attrition_risk TEXT DEFAULT 'Low',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS expense_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            revenue REAL NOT NULL DEFAULT 0,
            expenses REAL NOT NULL DEFAULT 0,
            profit_or_loss REAL NOT NULL DEFAULT 0,
            profit_margin REAL NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'Break-even',
            notes TEXT DEFAULT '',
            ai_provider TEXT DEFAULT '',
            ai_insights TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE
        )
    """)

    db.commit()
