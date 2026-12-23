from langgraph.graph import StateGraph, START, END

from agents.state import InvestigationState

from agents.tools import (
    collect_evidence,
    analyze_events,
    run_prediction,
    policy_validation
)


def prediction_router(state):

    if (
        state.get("telemetry")
        and state["cutoff_seconds"] == 60
        and not state["payment_events"]
        and not state["already_credited"]
        and state["transaction"]["status"] == "SUCCESS"
        and state["transaction"]["transaction_type"] == "DEPOSIT"
    ):
        return "predict"

    return "validate"


workflow = StateGraph(InvestigationState)

workflow.add_node(
    "collect_evidence",
    collect_evidence
)

workflow.add_node(
    "analyze_events",
    analyze_events
)

workflow.add_node(
    "predict",
    run_prediction
)

workflow.add_node(
    "validate",
    policy_validation
)

workflow.add_edge(
    START,
    "collect_evidence"
)

workflow.add_edge(
    "collect_evidence",
    "analyze_events"
)

workflow.add_conditional_edges(
    "analyze_events",
    prediction_router,
    {
        "predict": "predict",
        "validate": "validate"
    }
)

workflow.add_edge(
    "predict",
    "validate"
)

workflow.add_edge(
    "validate",
    END
)

investigation_agent = workflow.compile()


def investigate_transaction(
    transaction_id,
    cutoff_seconds=60,
    telemetry=None
):

    initial_state = {
        "transaction_id": str(transaction_id),
        "cutoff_seconds": cutoff_seconds,
        "investigation_trace": []
    }

    if telemetry is not None:
        initial_state["telemetry"] = telemetry

    return investigation_agent.invoke(
        initial_state
    )