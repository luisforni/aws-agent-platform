from typing import Annotated, Any

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from src.core.models import AgentName, FraudAlert, IntentType, Transaction


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    query: str
    account_id: str
    session_id: str
    intent: IntentType
    next_agent: AgentName | None
    balance_result: dict[str, Any] | None
    transaction_result: list[Transaction] | None
    fraud_result: list[FraudAlert] | None
    final_answer: str | None
    error: str | None
    retry_count: int
