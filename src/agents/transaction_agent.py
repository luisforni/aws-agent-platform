from langchain_core.messages import AIMessage

from src.core.llm_factory import get_llm
from src.core.models import TransactionType
from src.graph.state import AgentState
from src.services.dynamodb_service import DynamoDBService

DEFAULT_PERIOD_DAYS = 30


def transaction_node(state: AgentState) -> dict:
    db = DynamoDBService()

    try:
        transactions = db.get_transactions(state["account_id"], days=DEFAULT_PERIOD_DAYS)
    except Exception as exc:
        return {
            "error": f"Transaction agent failed: {exc}",
            "retry_count": (state.get("retry_count") or 0) + 1,
        }

    total_debits = sum(
        t.amount for t in transactions if t.transaction_type == TransactionType.DEBIT
    )
    total_credits = sum(
        t.amount for t in transactions if t.transaction_type == TransactionType.CREDIT
    )

    summary = {
        "account_id": state["account_id"],
        "period_days": DEFAULT_PERIOD_DAYS,
        "total_debits": str(total_debits),
        "total_credits": str(total_credits),
        "net_flow": str(total_credits - total_debits),
        "transaction_count": len(transactions),
        "transactions": [t.model_dump(mode="json") for t in transactions[:10]],
    }

    prompt = (
        f"The user asked: '{state['query']}'\n\n"
        f"Transaction summary (last {DEFAULT_PERIOD_DAYS} days): {summary}\n\n"
        "Provide a clear, concise answer in the same language as the user's query."
    )

    response = get_llm().invoke(prompt)
    answer = response.content

    return {
        "transaction_result": transactions,
        "final_answer": answer,
        "error": None,
        "messages": [AIMessage(content=answer)],
    }
