import json

from langchain_core.messages import HumanMessage, SystemMessage

from src.core.llm_factory import get_llm
from src.core.models import AgentName, IntentType
from src.graph.state import AgentState

_SYSTEM_PROMPT = """You are a banking operations supervisor. Your job is to classify the user's query
and route it to the correct specialist agent.

Available agents:
- balance_agent: account balance and account information queries
- transaction_agent: transaction history, spending analysis, recent movements
- fraud_agent: fraud detection, suspicious activity, security alerts

Respond with a JSON object in this exact format:
{"intent": "<balance|transactions|fraud_alert>", "next_agent": "<balance_agent|transaction_agent|fraud_agent>"}

Do not add any explanation outside the JSON."""


def supervisor_node(state: AgentState) -> dict:
    llm = get_llm()

    messages = [
        SystemMessage(content=_SYSTEM_PROMPT),
        HumanMessage(content=state["query"]),
    ]

    try:
        response = llm.invoke(messages)
        parsed = json.loads(response.content)
        intent = IntentType(parsed.get("intent", IntentType.UNKNOWN))
        next_agent = AgentName(parsed.get("next_agent", AgentName.BALANCE))
    except Exception as exc:
        return {
            "error": f"Supervisor failed to classify intent: {exc}",
            "intent": IntentType.UNKNOWN,
            "next_agent": None,
            "retry_count": (state.get("retry_count") or 0) + 1,
            "messages": [HumanMessage(content=state["query"])],
        }

    return {
        "intent": intent,
        "next_agent": next_agent,
        "error": None,
        "messages": [HumanMessage(content=state["query"])],
    }
