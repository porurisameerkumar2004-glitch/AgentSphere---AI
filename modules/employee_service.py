from functools import lru_cache
import json
from pathlib import Path

import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from modules import ai_providers

BASE_DIR = Path(__file__).resolve().parent.parent
EMPLOYEE_CSV = BASE_DIR / "data" / "employee_data.csv"
WORKFORCE_CSV = BASE_DIR / "data" / "workforce_data.csv"

ATTRITION_FEATURES = ["experience", "satisfaction", "overtime", "monthly_income"]


@lru_cache(maxsize=1)
def _get_attrition_model():
    """Train and cache an attrition risk classifier on data/employee_data.csv."""
    if not EMPLOYEE_CSV.exists():
        return None
    df = pd.read_csv(EMPLOYEE_CSV)
    X = df[ATTRITION_FEATURES]
    y = df["attrition"]
    model = RandomForestClassifier(n_estimators=80, random_state=42)
    model.fit(X, y)
    return model


def predict_attrition_risk(experience_years, satisfaction, overtime, monthly_salary):
    """Return 'Low', 'Medium', or 'High' attrition risk plus probability."""
    experience_years = max(0.0, float(experience_years))
    satisfaction = min(5, max(1, int(satisfaction)))
    overtime_flag = 1 if int(overtime) else 0
    monthly_salary = max(0.0, float(monthly_salary))

    model = _get_attrition_model()
    if model is not None:
        features_df = pd.DataFrame([{
            "experience": experience_years,
            "satisfaction": satisfaction,
            "overtime": overtime_flag,
            "monthly_income": monthly_salary,
        }])
        prob = float(model.predict_proba(features_df)[0][1])
    else:
        prob = 0.2
        if satisfaction <= 2:
            prob += 0.35
        if overtime_flag:
            prob += 0.25
        if monthly_salary < 35000:
            prob += 0.15
        prob = min(0.95, prob)

    if prob >= 0.6:
        label = "High"
    elif prob >= 0.35:
        label = "Medium"
    else:
        label = "Low"

    return label, round(prob * 100, 1)


def get_workforce_benchmarks():
    """Load latest department benchmarks from data/workforce_data.csv."""
    if not WORKFORCE_CSV.exists():
        return []
    df = pd.read_csv(WORKFORCE_CSV)
    latest_month = df["month"].max()
    latest = df[df["month"] == latest_month]
    return latest.to_dict(orient="records")


def analyze_workforce_with_ai(employees, provider="auto"):
    """Use Gemini/Groq to analyze employee roster, payroll, overtime, and retention risks."""
    status = ai_providers.get_ai_provider_status()
    if not status["any_configured"]:
        return {
            "available": False,
            "provider": None,
            "insights": None,
            "message": "Configure a Gemini or Grok/Groq key in Settings for AI workforce insights.",
        }

    total_payroll = sum(float(e["monthly_salary"]) for e in employees)
    high_risk = [e["name"] for e in employees if e.get("attrition_risk") == "High"]
    overtime_count = sum(1 for e in employees if e.get("overtime"))

    summary = {
        "total_employees": len(employees),
        "monthly_payroll_inr": round(total_payroll, 2),
        "employees_on_overtime": overtime_count,
        "high_attrition_risk_count": len(high_risk),
        "employees": [
            {
                "name": e["name"],
                "role": e["role"],
                "department": e["department"],
                "experience_years": e["experience_years"],
                "satisfaction": e["satisfaction"],
                "overtime": bool(e["overtime"]),
                "monthly_salary": e["monthly_salary"],
                "attrition_risk": e["attrition_risk"],
            }
            for e in employees[:25]
        ],
    }

    prompt = f"""
You are AgentSphere AI's Chief People & Operations Officer.
Analyze this employee roster and provide practical HR, workload, and retention recommendations.

WORKFORCE DATA:
{json.dumps(summary, indent=2)}

Provide:
1. Summary of team health, monthly payroll cost (₹), and retention risks.
2. Top 3 actionable recommendations to reduce burnout/attrition and optimize productivity.
Keep it concise and grounded only in the numbers above.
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
