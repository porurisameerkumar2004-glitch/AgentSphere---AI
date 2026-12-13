
from functools import lru_cache
import json
from pathlib import Path

import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from modules import ai_providers

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_HISTORY_CSV = BASE_DIR / "datasets" / "project_history.csv"

FEATURES = [
    "planned_days",
    "days_elapsed",
    "progress_percent",
    "workload_percent",
    "team_size",
    "complexity_score"
]

TARGET = "delay_days"


@lru_cache(maxsize=1)
def _get_deadline_model():
    """Train and cache a RandomForestRegressor on project_history.csv."""
    if not PROJECT_HISTORY_CSV.exists():
        return None
    df = pd.read_csv(PROJECT_HISTORY_CSV)
    X = df[FEATURES]
    y = df[TARGET]
    model = RandomForestRegressor(n_estimators=100, random_state=42)
    model.fit(X, y)
    return model


def get_starter_projects(limit=5):
    """Return starter projects from project_history.csv to pre-populate a user's workspace."""
    if not PROJECT_HISTORY_CSV.exists():
        return []
    df = pd.read_csv(PROJECT_HISTORY_CSV).head(limit)
    starter = []
    for _, row in df.iterrows():
        delay = float(row["delay_days"])
        progress = int(row["progress_percent"])
        if progress >= 100:
            status = "Completed"
        elif delay >= 7:
            status = "At Risk"
        else:
            status = "In Progress"

        starter.append({
            "project_code": str(row["project_id"]),
            "name": str(row["project_name"]),
            "status": status,
            "planned_days": int(row["planned_days"]),
            "days_elapsed": int(row["days_elapsed"]),
            "progress_percent": progress,
            "workload_percent": int(row["workload_percent"]),
            "team_size": int(row["team_size"]),
            "complexity_score": int(row["complexity_score"]),
            "predicted_delay_days": round(delay, 1),
        })
    return starter


def predict_project_delay(
    planned_days,
    days_elapsed,
    progress_percent,
    workload_percent,
    team_size,
    complexity_score
):
    """Predict expected delay in days and schedule risk level."""
    planned_days = float(planned_days)
    days_elapsed = float(days_elapsed)
    progress_percent = float(progress_percent)
    workload_percent = float(workload_percent)
    team_size = float(team_size)
    complexity_score = float(complexity_score)

    if planned_days <= 0 or days_elapsed < 0 or team_size < 1:
        raise ValueError("Planned days and team size must be positive.")
    if not (0 <= progress_percent <= 100) or not (0 <= workload_percent <= 100):
        raise ValueError("Progress and workload must be between 0 and 100.")
    if not (1 <= complexity_score <= 5):
        raise ValueError("Complexity score must be between 1 and 5.")

    model = _get_deadline_model()
    if model is not None:
        features_df = pd.DataFrame([{
            "planned_days": planned_days,
            "days_elapsed": days_elapsed,
            "progress_percent": progress_percent,
            "workload_percent": workload_percent,
            "team_size": team_size,
            "complexity_score": complexity_score,
        }])
        predicted_delay = max(0.0, float(model.predict(features_df)[0]))
    else:
        pace_gap = max(0.0, (days_elapsed / planned_days) * 100 - progress_percent)
        predicted_delay = round((pace_gap * 0.15) + max(0.0, workload_percent - 75) * 0.2 + complexity_score * 0.8, 1)

    predicted_delay = round(predicted_delay, 1)

    if predicted_delay >= 7:
        risk_level = "High"
    elif predicted_delay >= 3:
        risk_level = "Medium"
    else:
        risk_level = "Low"

    return {
        "predicted_delay_days": predicted_delay,
        "expected_total_days": round(planned_days + predicted_delay, 1),
        "risk_level": risk_level,
    }


def analyze_deadline_with_ai(project_info, prediction_result, provider="auto"):
    """Generate Gemini/Groq schedule risk diagnosis and recovery plan."""
    status = ai_providers.get_ai_provider_status()
    if not status["any_configured"]:
        return {
            "available": False,
            "provider": None,
            "insights": None,
            "message": "Configure a Gemini or Grok/Groq key in Settings for AI schedule advice.",
        }

    prompt = f"""
You are AgentSphere AI's Senior Project Delivery Advisor.
Analyze this project's deadline prediction and recommend concrete steps to keep it on track.

PROJECT METRICS:
{json.dumps(project_info, indent=2)}

ML DEADLINE PREDICTION:
{json.dumps(prediction_result, indent=2)}

Provide:
1. Why this delay risk is occurring based on progress vs. elapsed days, workload, team size, and complexity.
2. 3 specific, actionable steps to reduce delay or protect the deadline.
Keep the response concise and practical.
"""

    res = ai_providers.ask_ai(prompt, provider=provider)
    if res.get("success"):
        return {
            "available": True,
            "provider": res.get("provider"),
            "insights": res.get("answer"),
            "message": None,
        }

    return {
        "available": False,
        "provider": None,
        "insights": None,
        "message": res.get("answer"),
    }
