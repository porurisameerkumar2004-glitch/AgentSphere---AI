
from agents import (
    finance_agent,
    developer_agent,
    marketing_agent,
    sales_agent,
    ceo_agent,
)

SCENARIOS = {
    "normal": "Normal Operation",
    "budget_cut": "Budget Cut",
    "demand_surge": "Demand Surge",
    "server_outage": "Server Outage",
    "competitor": "Competitor Entry",
}


def run_simulation(event):
    if event not in SCENARIOS:
        raise ValueError("Invalid business scenario")

    budget = 100000.0
    revenue = 150000.0
    expenses = 90000.0

    if event == "budget_cut":
        budget = 75000.0
        revenue = 140000.0
        expenses = 78000.0

    elif event == "demand_surge":
        budget = 110000.0
        revenue = 180000.0
        expenses = 108000.0

    elif event == "server_outage":
        budget = 100000.0
        revenue = 110000.0
        expenses = 102000.0

    elif event == "competitor":
        budget = 100000.0
        revenue = 125000.0
        expenses = 92000.0

    recommendations = [
        ("Finance", *finance_agent(event)),
        ("Developer", *developer_agent(event)),
        ("Marketing", *marketing_agent(event)),
        ("Sales", *sales_agent(event)),
    ]

    strategy = ceo_agent(event, recommendations)

    return {
        "event": event,
        "event_label": SCENARIOS[event],
        "budget": budget,
        "revenue": revenue,
        "expenses": expenses,
        "profit": revenue - expenses,
        "strategy": strategy,
        "recommendations": recommendations,
    }
