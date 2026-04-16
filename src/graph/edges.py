from src.core.models import AgentName, IntentType
from src.graph.state import AgentState

END_NODE = "__end__"
ERROR_NODE = "error_handler"
MAX_RETRIES = 2


def route_after_supervisor(state: AgentState) -> str:
    if state.get("error"):
        return ERROR_NODE

    next_agent = state.get("next_agent")
    intent = state.get("intent", IntentType.UNKNOWN)

    if next_agent == AgentName.BALANCE or intent == IntentType.BALANCE:
        return AgentName.BALANCE
    if next_agent == AgentName.TRANSACTION or intent == IntentType.TRANSACTIONS:
        return AgentName.TRANSACTION
    if next_agent == AgentName.FRAUD or intent == IntentType.FRAUD_ALERT:
        return AgentName.FRAUD

    return ERROR_NODE


def route_after_worker(state: AgentState) -> str:
    if state.get("error"):
        if (state.get("retry_count") or 0) < MAX_RETRIES:
            return AgentName.SUPERVISOR
        return ERROR_NODE

    return "responder"
