

import json
import math

from modules import ai_providers


EXPENSE_CATEGORIES = (
    "salaries",
    "infrastructure",
    "marketing",
    "operations",
    "other",
)


def calculate_finances(revenue, expenses, breakdown=None):
    try:
        revenue = float(revenue)
        expenses = float(expenses)
    except (TypeError, ValueError):
        raise ValueError("Revenue and expenses must be valid numbers")

    if not math.isfinite(revenue) or not math.isfinite(expenses):
        raise ValueError("Values must be finite numbers")

    if revenue < 0 or expenses < 0:
        raise ValueError("Values cannot be negative")

    cleaned_breakdown = {}
    if isinstance(breakdown, dict) and breakdown:
        breakdown_sum = 0.0
        for key in EXPENSE_CATEGORIES:
            raw = breakdown.get(key, 0)
            if raw in (None, ""):
                val = 0.0
            else:
                val = float(raw)
            if not math.isfinite(val) or val < 0:
                raise ValueError(f"Invalid expense amount for {key}")
            if val > 0:
                cleaned_breakdown[key] = round(val, 2)
                breakdown_sum += val

        if expenses == 0 and breakdown_sum > 0:
            expenses = breakdown_sum

    difference = revenue - expenses

    if difference > 0:
        status = "Profit"
    elif difference < 0:
        status = "Loss"
    else:
        status = "Break-even"

    margin = (
        (difference / revenue) * 100
        if revenue > 0 else 0.0
    )

    expense_ratio = (
        (expenses / revenue) * 100
        if revenue > 0 else (100.0 if expenses > 0 else 0.0)
    )

    return {
        "revenue": round(revenue, 2),
        "expenses": round(expenses, 2),
        "profit_or_loss": round(difference, 2),
        "profit_margin": round(margin, 2),
        "expense_ratio": round(expense_ratio, 2),
        "status": status,
        "breakdown": cleaned_breakdown,
    }


def analyze_finances_with_ai(financial_result, notes="", provider="auto"):
    """Generate AI cost optimization and margin insights using Gemini/Grok."""
    status = ai_providers.get_ai_provider_status()
    if not status["any_configured"]:
        return {
            "available": False,
            "provider": None,
            "insights": None,
            "message": (
                "AI insights are ready once you add a Gemini or Grok API key "
                "in Settings or .env."
            ),
        }

    notes_text = (notes or "").strip()[:1000]
    prompt = f"""
Analyze the following company financial calculation and provide concise, practical expense and profit optimization advice.

CALCULATED FIGURES (in INR ₹):
{json.dumps(financial_result, indent=2)}

ADDITIONAL CONTEXT / NOTES:
{notes_text or "None provided."}

Provide:
1. A brief financial health assessment (margin & expense ratio).
2. 3 concrete expense-management or revenue recommendations grounded strictly in the figures above.
3. Keep the response concise and structured with bullet points.
"""

    result = ai_providers.ask_ai(prompt, provider=provider)
    if result.get("success"):
        return {
            "available": True,
            "provider": result.get("provider"),
            "insights": result.get("answer"),
            "message": None,
        }

    return {
        "available": False,
        "provider": None,
        "insights": None,
        "message": result.get("answer") or "AI expense analysis is temporarily unavailable.",
    }
