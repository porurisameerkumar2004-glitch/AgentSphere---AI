
def finance_agent(event):
    if event == "budget_cut":
        return (
            "Reduce discretionary spending",
            "Protect essential operations and reduce low-priority costs."
        )

    if event == "server_outage":
        return (
            "Reserve emergency recovery funds",
            "Keep funds available for technical recovery."
        )

    return (
        "Monitor operating costs",
        "Track spending and maintain a contingency reserve."
    )


def developer_agent(event):
    if event == "server_outage":
        return (
            "Prioritize service restoration",
            "Restore critical services and investigate the cause."
        )

    if event == "demand_surge":
        return (
            "Check system capacity",
            "Verify that systems can handle increased activity."
        )

    return (
        "Review system reliability",
        "Monitor uptime, defects, and development progress."
    )


def marketing_agent(event):
    if event == "competitor":
        return (
            "Differentiate the offer",
            "Communicate product value to customers."
        )

    if event == "budget_cut":
        return (
            "Focus on measurable campaigns",
            "Prioritize marketing activities with trackable results."
        )

    if event == "demand_surge":
        return (
            "Coordinate marketing campaigns",
            "Match promotions to the company's service capacity."
        )

    return (
        "Review campaign performance",
        "Use campaign results to guide future marketing."
    )


def sales_agent(event):
    if event == "demand_surge":
        return (
            "Prioritize high-intent leads",
            "Focus on customers most likely to purchase."
        )

    if event == "competitor":
        return (
            "Strengthen customer retention",
            "Follow up with existing customers."
        )

    return (
        "Follow up on qualified leads",
        "Maintain the sales pipeline and record feedback."
    )


def ceo_agent(event, recommendations):
    if event == "server_outage":
        return (
            "Restore critical systems first, "
            "then resume normal business operations."
        )

    if event == "budget_cut":
        return (
            "Protect essential operations, reduce "
            "low-priority costs, and review results weekly."
        )

    if event == "demand_surge":
        return (
            "Coordinate technical capacity, sales, and "
            "marketing to serve increased demand."
        )

    if event == "competitor":
        return (
            "Differentiate the company's offer and "
            "prioritize customer retention."
        )

    return (
        "Maintain normal operations while monitoring "
        "costs, demand, and service quality."
    )


def generate_ml_business_recommendations(
    predicted_sales,
    predicted_revenue,
    predicted_expenses
):
    recommendations = []

    # Sales Agent
    if predicted_sales < 50000:
        recommendations.append({
            "agent": "Sales Agent",
            "message": "Review sales performance and customer demand."
        })
    else:
        recommendations.append({
            "agent": "Sales Agent",
            "message": "Monitor sales growth and customer demand."
        })

    # Marketing Agent
    recommendations.append({
        "agent": "Marketing Agent",
        "message": "Review campaign performance before changing marketing spend."
    })

    # Finance Agent
    if predicted_expenses > predicted_revenue:
        recommendations.append({
            "agent": "Finance Agent",
            "message": "Forecast expenses exceed revenue. Review the budget."
        })
    else:
        recommendations.append({
            "agent": "Finance Agent",
            "message": "Forecast revenue exceeds expenses. Continue monitoring costs."
        })

    # CEO Agent
    recommendations.append({
        "agent": "CEO Agent",
        "message": "Review all department recommendations before approving major decisions."
    })

    return recommendations


class Recommendations:
    """Collect department recommendations and a CEO decision for an event."""

    @staticmethod
    def for_event(event):

        department_agents = (
            ("Finance Agent", finance_agent),
            ("Developer Agent", developer_agent),
            ("Marketing Agent", marketing_agent),
            ("Sales Agent", sales_agent),
        )

        recommendations = []

        for agent_name, agent in department_agents:
            action, rationale = agent(event)

            recommendations.append({
                "agent": agent_name,
                "action": action,
                "message": rationale,
            })

        recommendations.append({
            "agent": "CEO Agent",
            "message": ceo_agent(event, recommendations),
        })

        return recommendations

    @staticmethod
    def for_forecast(
        predicted_sales,
        predicted_revenue,
        predicted_expenses
    ):
        return generate_ml_business_recommendations(
            predicted_sales,
            predicted_revenue,
            predicted_expenses
        )
