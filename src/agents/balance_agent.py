from langchain_core.messages import AIMessage

from src.core.exceptions import AccountNotFoundError
from src.core.llm_factory import get_llm
from src.graph.state import AgentState
from src.services.dynamodb_service import DynamoDBService


def balance_node(state: AgentState) -> dict:
    db = DynamoDBService()

    try:
        account = db.get_account(state["account_id"])
    except AccountNotFoundError as exc:
        return {
            "error": str(exc),
            "retry_count": (state.get("retry_count") or 0) + 1,
        }
    except Exception as exc:
        return {
            "error": f"Balance agent failed: {exc}",
            "retry_count": (state.get("retry_count") or 0) + 1,
        }

    balance_result = {
        "account_id": account.account_id,
        "owner_name": account.owner_name,
        "balance": str(account.balance),
        "currency": account.currency,
        "account_type": account.account_type,
    }

    prompt = (
        f"The user asked: '{state['query']}'\n\n"
        f"Account data: {balance_result}\n\n"
        "Provide a clear, concise answer in the same language as the user's query."
    )

    response = get_llm().invoke(prompt)
    answer = response.content

    return {
        "balance_result": balance_result,
        "final_answer": answer,
        "error": None,
        "messages": [AIMessage(content=answer)],
    }
