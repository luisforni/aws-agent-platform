from langchain_core.messages import AIMessage

from src.core.llm_factory import get_llm
from src.graph.state import AgentState
from src.services.dynamodb_service import DynamoDBService
from src.services.sns_service import SNSService
from src.tools.fraud_tools import analyze_fraud_patterns

RISK_SCORE_ALERT_THRESHOLD = 0.6


def fraud_node(state: AgentState) -> dict:
    db = DynamoDBService()
    sns = SNSService()

    try:
        transactions = db.get_transactions(state["account_id"], days=90)
        alerts, risk_score = analyze_fraud_patterns(state["account_id"], transactions)
    except Exception as exc:
        return {
            "error": f"Fraud agent failed: {exc}",
            "retry_count": (state.get("retry_count") or 0) + 1,
        }

    if alerts and risk_score >= RISK_SCORE_ALERT_THRESHOLD:
        try:
            sns.publish_fraud_alert(alerts[0])
        except Exception:
            pass

    fraud_summary = {
        "account_id": state["account_id"],
        "has_alerts": bool(alerts),
        "alert_count": len(alerts),
        "risk_score": risk_score,
        "alerts": [a.model_dump(mode="json") for a in alerts],
    }

    prompt = (
        f"The user asked: '{state['query']}'\n\n"
        f"Fraud analysis result: {fraud_summary}\n\n"
        "Provide a clear, concise answer in the same language as the user's query. "
        "If fraud was detected, communicate it clearly and recommend the user contact their bank immediately."
    )

    response = get_llm().invoke(prompt)
    answer = response.content

    return {
        "fraud_result": alerts,
        "final_answer": answer,
        "error": None,
        "messages": [AIMessage(content=answer)],
    }
