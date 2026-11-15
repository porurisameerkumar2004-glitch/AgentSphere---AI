
import sqlite3
from flask import g

DATABASE_PATH = "agentsphere.db"


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()

    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS simulations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            event TEXT NOT NULL,
            event_label TEXT NOT NULL,
            created_at TEXT NOT NULL,
            budget REAL NOT NULL,
            revenue REAL NOT NULL,
            expenses REAL NOT NULL,
            profit REAL NOT NULL,
            strategy TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS recommendations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            simulation_id INTEGER NOT NULL,
            agent TEXT NOT NULL,
            decision TEXT NOT NULL,
            rationale TEXT NOT NULL,
            FOREIGN KEY (simulation_id) REFERENCES simulations(id)
                ON DELETE CASCADE
        );
    """)

    db.commit()
