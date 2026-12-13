

import pandas as pd


# -----------------------------------------
# 1. GET USER SIMULATION SUMMARY
# -----------------------------------------

def get_simulation_summary(connection, user_id):

    query = """
        SELECT
            COUNT(*) AS total_simulations,
            COALESCE(SUM(budget), 0) AS total_budget,
            COALESCE(SUM(revenue), 0) AS total_revenue,
            COALESCE(SUM(expenses), 0) AS total_expenses,
            COALESCE(SUM(profit), 0) AS total_profit
        FROM simulations
        WHERE user_id = ?
    """

    row = connection.execute(
        query,
        (user_id,)
    ).fetchone()

    if row is None:
        return {
            "total_simulations": 0,
            "total_budget": 0,
            "total_revenue": 0,
            "total_expenses": 0,
            "total_profit": 0
        }

    return {
        "total_simulations": row["total_simulations"],
        "total_budget": float(row["total_budget"]),
        "total_revenue": float(row["total_revenue"]),
        "total_expenses": float(row["total_expenses"]),
        "total_profit": float(row["total_profit"])
    }


def get_chatbot_business_context(connection, user_id):
    """Return aggregate metrics, simulations, projects, employees, and expenses for the AI chatbot."""
    summary = get_simulation_summary(connection, user_id)
    recent_rows = connection.execute(
        """
        SELECT event_label, created_at, budget, revenue, expenses, profit, strategy
        FROM simulations
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 5
        """,
        (user_id,)
    ).fetchall()

    project_rows = connection.execute(
        """
        SELECT project_code, name, status, progress_percent, workload_percent, team_size, predicted_delay_days
        FROM projects
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 10
        """,
        (user_id,)
    ).fetchall()

    employee_rows = connection.execute(
        """
        SELECT name, role, department, monthly_salary, satisfaction, overtime, attrition_risk
        FROM employees
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 15
        """,
        (user_id,)
    ).fetchall()

    expense_rows = connection.execute(
        """
        SELECT revenue, expenses, profit_or_loss, profit_margin, status, created_at
        FROM expense_records
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 5
        """,
        (user_id,)
    ).fetchall()

    return {
        "simulation_summary": summary,
        "recent_simulations": [dict(row) for row in recent_rows],
        "projects": [dict(row) for row in project_rows],
        "employees": [dict(row) for row in employee_rows],
        "recent_expense_calculations": [dict(row) for row in expense_rows],
    }


# -----------------------------------------
# 2. GET FINANCIAL SUMMARY FROM CSV
# -----------------------------------------

def get_finance_csv_summary(file_path):

    try:

        df = pd.read_csv(file_path)

        required_columns = [
            "revenue",
            "expenses"
        ]

        for column in required_columns:

            if column not in df.columns:

                raise ValueError(
                    f"Missing required column: {column}"
                )

        revenue = pd.to_numeric(
            df["revenue"],
            errors="coerce"
        ).fillna(0).sum()

        expenses = pd.to_numeric(
            df["expenses"],
            errors="coerce"
        ).fillna(0).sum()

        profit = revenue - expenses

        return {
            "revenue": round(float(revenue), 2),
            "expenses": round(float(expenses), 2),
            "profit_or_loss": round(float(profit), 2)
        }

    except FileNotFoundError:

        raise FileNotFoundError(
            f"Finance CSV file not found: {file_path}"
        )

    except pd.errors.EmptyDataError:

        raise ValueError(
            "The finance CSV file is empty."
        )
