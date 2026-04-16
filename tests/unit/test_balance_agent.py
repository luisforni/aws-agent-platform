from unittest.mock import MagicMock, patch

import pytest

from src.core.exceptions import AccountNotFoundError
from src.core.models import IntentType
from src.agents.balance_agent import balance_node


@pytest.fixture
def base_state(account_id, session_id):
    return {
        "messages": [],
        "query": "What is my balance?",
        "account_id": account_id,
        "session_id": session_id,
        "intent": IntentType.BALANCE,
        "next_agent": "balance_agent",
        "balance_result": None,
        "transaction_result": None,
        "fraud_result": None,
        "final_answer": None,
        "error": None,
        "retry_count": 0,
    }


def test_balance_node_returns_answer(
    mock_llm_balance, base_state, sample_account, account_id
):
    with patch("src.agents.balance_agent.DynamoDBService") as mock_db_cls:
        mock_db = MagicMock()
        mock_db.get_account.return_value = sample_account
        mock_db_cls.return_value = mock_db

        result = balance_node(base_state)

    assert result["error"] is None
    assert result["final_answer"] == "Your current balance is $125,000.50 ARS."
    assert result["balance_result"]["account_id"] == account_id
    assert result["balance_result"]["owner_name"] == "Juan Pérez"


def test_balance_node_includes_currency_and_type(
    mock_llm_balance, base_state, sample_account
):
    with patch("src.agents.balance_agent.DynamoDBService") as mock_db_cls:
        mock_db = MagicMock()
        mock_db.get_account.return_value = sample_account
        mock_db_cls.return_value = mock_db

        result = balance_node(base_state)

    assert result["balance_result"]["currency"] == "ARS"
    assert result["balance_result"]["account_type"] == "checking"


def test_balance_node_sets_error_on_account_not_found(base_state, account_id):
    with patch("src.agents.balance_agent.DynamoDBService") as mock_db_cls:
        mock_db = MagicMock()
        mock_db.get_account.side_effect = AccountNotFoundError(account_id)
        mock_db_cls.return_value = mock_db

        result = balance_node(base_state)

    assert result["error"] is not None
    assert account_id in result["error"]
    assert result["retry_count"] == 1


def test_balance_node_sets_error_on_unexpected_exception(base_state):
    with patch("src.agents.balance_agent.DynamoDBService") as mock_db_cls:
        mock_db = MagicMock()
        mock_db.get_account.side_effect = Exception("DynamoDB connection failed")
        mock_db_cls.return_value = mock_db

        result = balance_node(base_state)

    assert result["error"] is not None
    assert result["retry_count"] == 1


def test_balance_node_appends_ai_message(
    mock_llm_balance, base_state, sample_account
):
    with patch("src.agents.balance_agent.DynamoDBService") as mock_db_cls:
        mock_db = MagicMock()
        mock_db.get_account.return_value = sample_account
        mock_db_cls.return_value = mock_db

        result = balance_node(base_state)

    assert len(result["messages"]) == 1
    assert result["messages"][0].content == "Your current balance is $125,000.50 ARS."
