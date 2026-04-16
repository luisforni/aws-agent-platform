from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from src.core.models import IntentType, TransactionType
from src.agents.transaction_agent import transaction_node


@pytest.fixture
def base_state(account_id, session_id):
    return {
        "messages": [],
        "query": "Show me my last transactions",
        "account_id": account_id,
        "session_id": session_id,
        "intent": IntentType.TRANSACTIONS,
        "next_agent": "transaction_agent",
        "balance_result": None,
        "transaction_result": None,
        "fraud_result": None,
        "final_answer": None,
        "error": None,
        "retry_count": 0,
    }


def test_transaction_node_returns_answer(
    mock_llm_transaction, base_state, sample_transactions
):
    with patch("src.agents.transaction_agent.DynamoDBService") as mock_db_cls:
        mock_db = MagicMock()
        mock_db.get_transactions.return_value = sample_transactions
        mock_db_cls.return_value = mock_db

        result = transaction_node(base_state)

    assert result["error"] is None
    assert result["final_answer"] == "In the last 30 days you had 5 transactions."
    assert result["transaction_result"] == sample_transactions


def test_transaction_node_passes_correct_period(
    mock_llm_transaction, base_state, sample_transactions
):
    with patch("src.agents.transaction_agent.DynamoDBService") as mock_db_cls:
        mock_db = MagicMock()
        mock_db.get_transactions.return_value = sample_transactions
        mock_db_cls.return_value = mock_db

        transaction_node(base_state)

        mock_db.get_transactions.assert_called_once_with(base_state["account_id"], days=30)


def test_transaction_node_sets_error_on_exception(base_state):
    with patch("src.agents.transaction_agent.DynamoDBService") as mock_db_cls:
        mock_db = MagicMock()
        mock_db.get_transactions.side_effect = Exception("Timeout")
        mock_db_cls.return_value = mock_db

        result = transaction_node(base_state)

    assert result["error"] is not None
    assert result["retry_count"] == 1


def test_transaction_node_handles_empty_transactions(mock_llm_transaction, base_state):
    with patch("src.agents.transaction_agent.DynamoDBService") as mock_db_cls:
        mock_db = MagicMock()
        mock_db.get_transactions.return_value = []
        mock_db_cls.return_value = mock_db

        result = transaction_node(base_state)

    assert result["error"] is None
    assert result["transaction_result"] == []


def test_transaction_node_appends_ai_message(
    mock_llm_transaction, base_state, sample_transactions
):
    with patch("src.agents.transaction_agent.DynamoDBService") as mock_db_cls:
        mock_db = MagicMock()
        mock_db.get_transactions.return_value = sample_transactions
        mock_db_cls.return_value = mock_db

        result = transaction_node(base_state)

    assert len(result["messages"]) == 1
