import json
from unittest.mock import MagicMock, patch

import pytest

from src.core.models import AgentName, IntentType
from src.graph.builder import build_graph
from src.graph.state import AgentState


@pytest.fixture
def initial_state(account_id, session_id):
    return AgentState(
        messages=[],
        query="What is my current balance?",
        account_id=account_id,
        session_id=session_id,
        intent=IntentType.UNKNOWN,
        next_agent=None,
        balance_result=None,
        transaction_result=None,
        fraud_result=None,
        final_answer=None,
        error=None,
        retry_count=0,
    )


def _mock_llm(content: str) -> MagicMock:
    instance = MagicMock()
    instance.invoke.return_value = MagicMock(content=content)
    return instance


def test_graph_routes_to_balance_agent(initial_state, sample_account):
    with patch("src.agents.supervisor.get_llm") as sup, \
         patch("src.agents.balance_agent.get_llm") as bal, \
         patch("src.agents.balance_agent.DynamoDBService") as mock_db_cls:

        sup.return_value = _mock_llm(
            json.dumps({"intent": "balance", "next_agent": "balance_agent"})
        )
        bal.return_value = _mock_llm("Balance is $125,000.50 ARS.")

        mock_db = MagicMock()
        mock_db.get_account.return_value = sample_account
        mock_db_cls.return_value = mock_db

        final_state = build_graph().invoke(initial_state)

    assert final_state["intent"] == IntentType.BALANCE
    assert final_state["final_answer"] == "Balance is $125,000.50 ARS."
    assert final_state["error"] is None


def test_graph_routes_to_transaction_agent(initial_state, sample_transactions):
    state = {**initial_state, "query": "Show me my last transactions"}

    with patch("src.agents.supervisor.get_llm") as sup, \
         patch("src.agents.transaction_agent.get_llm") as txn, \
         patch("src.agents.transaction_agent.DynamoDBService") as mock_db_cls:

        sup.return_value = _mock_llm(
            json.dumps({"intent": "transactions", "next_agent": "transaction_agent"})
        )
        txn.return_value = _mock_llm("You have 5 transactions.")

        mock_db = MagicMock()
        mock_db.get_transactions.return_value = sample_transactions
        mock_db_cls.return_value = mock_db

        final_state = build_graph().invoke(state)

    assert final_state["intent"] == IntentType.TRANSACTIONS
    assert final_state["final_answer"] == "You have 5 transactions."
    assert final_state["error"] is None


def test_graph_routes_to_fraud_agent(initial_state, sample_transactions):
    state = {**initial_state, "query": "Is there fraud on my account?"}

    with patch("src.agents.supervisor.get_llm") as sup, \
         patch("src.agents.fraud_agent.get_llm") as fraud, \
         patch("src.agents.fraud_agent.DynamoDBService") as mock_db_cls, \
         patch("src.agents.fraud_agent.SNSService"), \
         patch("src.agents.fraud_agent.analyze_fraud_patterns") as mock_analyze:

        sup.return_value = _mock_llm(
            json.dumps({"intent": "fraud_alert", "next_agent": "fraud_agent"})
        )
        fraud.return_value = _mock_llm("No suspicious activity found.")

        mock_db = MagicMock()
        mock_db.get_transactions.return_value = sample_transactions
        mock_db_cls.return_value = mock_db
        mock_analyze.return_value = ([], 0.0)

        final_state = build_graph().invoke(state)

    assert final_state["intent"] == IntentType.FRAUD_ALERT
    assert final_state["final_answer"] == "No suspicious activity found."
    assert final_state["error"] is None


def test_graph_handles_supervisor_error_gracefully(initial_state):
    with patch("src.agents.supervisor.get_llm") as sup:
        instance = MagicMock()
        instance.invoke.side_effect = Exception("LLM unavailable")
        sup.return_value = instance

        final_state = build_graph().invoke(initial_state)

    assert final_state["final_answer"] is not None
    assert "unable to complete" in final_state["final_answer"].lower()


def test_graph_state_has_messages_after_execution(initial_state, sample_account):
    with patch("src.agents.supervisor.get_llm") as sup, \
         patch("src.agents.balance_agent.get_llm") as bal, \
         patch("src.agents.balance_agent.DynamoDBService") as mock_db_cls:

        sup.return_value = _mock_llm(
            json.dumps({"intent": "balance", "next_agent": "balance_agent"})
        )
        bal.return_value = _mock_llm("Balance OK.")

        mock_db = MagicMock()
        mock_db.get_account.return_value = sample_account
        mock_db_cls.return_value = mock_db

        final_state = build_graph().invoke(initial_state)

    assert len(final_state["messages"]) >= 1
