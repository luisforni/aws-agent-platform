from langgraph.graph import END, StateGraph

from src.core.models import AgentName
from src.graph.edges import ERROR_NODE, route_after_supervisor, route_after_worker
from src.graph.state import AgentState
from src.agents.supervisor import supervisor_node
from src.agents.balance_agent import balance_node
from src.agents.transaction_agent import transaction_node
from src.agents.fraud_agent import fraud_node


def _responder_node(state: AgentState) -> dict:
    answer = state.get("final_answer") or "I could not process your request."
    return {"final_answer": answer}


def _error_handler_node(state: AgentState) -> dict:
    error = state.get("error", "An unexpected error occurred.")
    return {
        "final_answer": f"I'm sorry, I was unable to complete your request. ({error})",
        "error": None,
    }


def build_graph() -> StateGraph:
    graph = StateGraph(AgentState)

    graph.add_node(AgentName.SUPERVISOR, supervisor_node)
    graph.add_node(AgentName.BALANCE, balance_node)
    graph.add_node(AgentName.TRANSACTION, transaction_node)
    graph.add_node(AgentName.FRAUD, fraud_node)
    graph.add_node("responder", _responder_node)
    graph.add_node(ERROR_NODE, _error_handler_node)

    graph.set_entry_point(AgentName.SUPERVISOR)

    graph.add_conditional_edges(
        AgentName.SUPERVISOR,
        route_after_supervisor,
        {
            AgentName.BALANCE: AgentName.BALANCE,
            AgentName.TRANSACTION: AgentName.TRANSACTION,
            AgentName.FRAUD: AgentName.FRAUD,
            ERROR_NODE: ERROR_NODE,
        },
    )

    for worker in (AgentName.BALANCE, AgentName.TRANSACTION, AgentName.FRAUD):
        graph.add_conditional_edges(
            worker,
            route_after_worker,
            {
                "responder": "responder",
                AgentName.SUPERVISOR: AgentName.SUPERVISOR,
                ERROR_NODE: ERROR_NODE,
            },
        )

    graph.add_edge("responder", END)
    graph.add_edge(ERROR_NODE, END)

    return graph.compile()


graph = build_graph()
