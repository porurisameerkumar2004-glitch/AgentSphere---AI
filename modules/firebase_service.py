import os
import threading

import firebase_admin
from firebase_admin import credentials, firestore

from config import get_firebase_credentials_info

_lock = threading.Lock()
_app_name = "agentsphere_firestore"


def reset_firebase_client():
    """Reset cached Firebase app so new credentials take effect immediately."""
    with _lock:
        try:
            existing = firebase_admin.get_app(_app_name)
            firebase_admin.delete_app(existing)
        except ValueError:
            pass


def _get_firestore_client():
    """Return an initialized Firestore client or None if not configured."""
    cred_info = get_firebase_credentials_info()
    if not cred_info:
        return None

    with _lock:
        try:
            app = firebase_admin.get_app(_app_name)
        except ValueError:
            cred = credentials.Certificate(cred_info)
            bucket = os.getenv("FIREBASE_STORAGE_BUCKET", "").strip()
            options = {"storageBucket": bucket} if bucket else None
            app = firebase_admin.initialize_app(cred, options=options, name=_app_name)

        database_id = os.getenv("FIREBASE_DATABASE_ID", "").strip()
        if database_id:
            return firestore.client(app=app, database_id=database_id)
        return firestore.client(app=app)


def get_firebase_status():
    """Return Firebase Cloud Firestore status without exposing private key secrets."""
    cred_info = get_firebase_credentials_info()
    configured_project = os.getenv("FIREBASE_PROJECT_ID", "").strip() or None
    if not cred_info:
        return {
            "configured": False,
            "connected": False,
            "project_id": configured_project,
            "client_email": None,
            "error": None,
        }

    return {
        "configured": True,
        "connected": True,
        "project_id": cred_info.get("project_id") or configured_project,
        "client_email": cred_info.get("client_email"),
        "error": None,
    }


def sync_record(collection_name, user_id, record_id, data):
    """Upsert a single record under users/{user_id}/{collection_name}/{record_id}."""
    try:
        db = _get_firestore_client()
        if db is None:
            return False

        doc_ref = (
            db.collection("users")
            .document(str(user_id))
            .collection(collection_name)
            .document(str(record_id))
        )
        payload = dict(data)
        payload["user_id"] = int(user_id)
        payload["synced_at"] = firestore.SERVER_TIMESTAMP
        doc_ref.set(payload, merge=True)
        return True
    except Exception:
        return False


def delete_record(collection_name, user_id, record_id):
    """Delete a single record from Firestore if configured."""
    try:
        db = _get_firestore_client()
        if db is None:
            return False

        (
            db.collection("users")
            .document(str(user_id))
            .collection(collection_name)
            .document(str(record_id))
            .delete()
        )
        return True
    except Exception:
        return False


def test_firebase_connection():
    """Verify Firestore credentials by writing and removing a lightweight health doc."""
    db = _get_firestore_client()
    if db is None:
        raise RuntimeError("Firebase service account is not configured.")

    ref = db.collection("_agentsphere_health").document("ping")
    ref.set({"status": "ok", "timestamp": firestore.SERVER_TIMESTAMP})
    ref.delete()
    return True


def sync_all_user_data(sqlite_db, user_id):
    """Sync all user projects, employees, simulations, and expenses to Firestore."""
    db = _get_firestore_client()
    if db is None:
        raise RuntimeError("Firebase service account is not configured.")

    counts = {"projects": 0, "employees": 0, "simulations": 0, "expenses": 0}

    for row in sqlite_db.execute("SELECT * FROM projects WHERE user_id = ?", (user_id,)).fetchall():
        if sync_record("projects", user_id, row["id"], dict(row)):
            counts["projects"] += 1

    for row in sqlite_db.execute("SELECT * FROM employees WHERE user_id = ?", (user_id,)).fetchall():
        if sync_record("employees", user_id, row["id"], dict(row)):
            counts["employees"] += 1

    for row in sqlite_db.execute("SELECT * FROM simulations WHERE user_id = ?", (user_id,)).fetchall():
        if sync_record("simulations", user_id, row["id"], dict(row)):
            counts["simulations"] += 1

    for row in sqlite_db.execute("SELECT * FROM expense_records WHERE user_id = ?", (user_id,)).fetchall():
        if sync_record("expenses", user_id, row["id"], dict(row)):
            counts["expenses"] += 1

    return counts
