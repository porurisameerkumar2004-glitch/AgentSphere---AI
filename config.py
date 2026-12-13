
import json
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
FIREBASE_KEY_FILE = BASE_DIR / "firebase-key.json"

# Load environment variables from .env
load_dotenv(ENV_PATH)

PLACEHOLDER_VALUES = {
    "",
    "your_gemini_api_key",
    "your_grok_api_key",
    "replace_with_a_long_random_secret",
}


def is_configured(value):
    """Return True if an env value is non-empty and not a template placeholder."""
    return bool(value and value.strip() and value.strip() not in PLACEHOLDER_VALUES)


def get_secret_key():
    """Return configured Flask secret key or a safe development fallback."""
    key = os.getenv("SECRET_KEY") or os.getenv("FLASK_SECRET_KEY")
    if is_configured(key):
        return key.strip()
    return "development-secret-change-before-deployment"


def get_gemini_api_key():
    """Return configured Gemini API key or None."""
    key = os.getenv("GEMINI_API_KEY")
    return key.strip() if is_configured(key) else None


def get_grok_api_key():
    """Return configured Grok API key or None."""
    key = os.getenv("GROK_API_KEY")
    return key.strip() if is_configured(key) else None


def get_firebase_credentials_info():
    """Return parsed Firebase service account dict if configured, else None."""
    raw_json = os.getenv("FIREBASE_CREDENTIALS_JSON", "").strip()
    if raw_json.startswith("{"):
        try:
            data = json.loads(raw_json)
            if isinstance(data, dict) and data.get("project_id") and data.get("private_key"):
                return data
        except json.JSONDecodeError:
            pass

    path_env = os.getenv("FIREBASE_CREDENTIALS_PATH", "").strip()
    candidates = []
    if path_env:
        p = Path(path_env)
        candidates.append(p if p.is_absolute() else (BASE_DIR / p))
    candidates.append(FIREBASE_KEY_FILE)

    for candidate in candidates:
        if candidate.exists() and candidate.is_file():
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
                if isinstance(data, dict) and data.get("project_id") and data.get("private_key"):
                    return data
            except (OSError, json.JSONDecodeError):
                continue

    return None


def save_firebase_credentials(json_text):
    """Validate and save Firebase service account JSON to firebase-key.json and .env."""
    data = json.loads(json_text)
    required = {"type", "project_id", "private_key", "client_email"}
    missing = [k for k in required if not data.get(k)]
    if missing:
        raise ValueError(f"Invalid Firebase service account JSON (missing: {', '.join(missing)})")

    FIREBASE_KEY_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    save_env_keys(extra_updates={"FIREBASE_CREDENTIALS_PATH": "firebase-key.json"})
    return data["project_id"]


def clear_firebase_credentials():
    """Remove saved firebase-key.json and clear env configuration."""
    if FIREBASE_KEY_FILE.exists():
        FIREBASE_KEY_FILE.unlink()
    os.environ.pop("FIREBASE_CREDENTIALS_JSON", None)
    os.environ.pop("FIREBASE_CREDENTIALS_PATH", None)
    save_env_keys(extra_updates={"FIREBASE_CREDENTIALS_PATH": ""})


def save_env_keys(gemini_key=None, grok_key=None, extra_updates=None):
    """Persist updated keys into .env and current process environment."""
    existing_lines = []
    if ENV_PATH.exists():
        existing_lines = ENV_PATH.read_text(encoding="utf-8").splitlines()

    updates = {}
    if gemini_key is not None:
        updates["GEMINI_API_KEY"] = gemini_key.strip()
        os.environ["GEMINI_API_KEY"] = gemini_key.strip()
    if grok_key is not None:
        updates["GROK_API_KEY"] = grok_key.strip()
        os.environ["GROK_API_KEY"] = grok_key.strip()
    if isinstance(extra_updates, dict):
        for k_clean, val in extra_updates.items():
            val_str = str(val).strip()
            updates[k_clean] = val_str
            os.environ[k_clean] = val_str

    new_lines = []
    seen = set()
    for line in existing_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            new_lines.append(line)
            continue
        k, _ = line.split("=", 1)
        k_clean = k.strip()
        if k_clean in updates:
            new_lines.append(f"{k_clean}={updates[k_clean]}")
            seen.add(k_clean)
        else:
            new_lines.append(line)

    for k_clean, val in updates.items():
        if k_clean not in seen:
            new_lines.append(f"{k_clean}={val}")

    ENV_PATH.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


# Backwards-compatible module constants
SECRET_KEY = get_secret_key()
GEMINI_API_KEY = get_gemini_api_key()
GROK_API_KEY = get_grok_api_key()
