import json
from unittest.mock import MagicMock, patch

import pytest

from src.core.models import AgentName, IntentType
from src.agents.supervisor import supervisor_node


@pytest.fixture
def base_state(account_id, session_id):
    return {
        "messages": [],
        "query": "",
        "account_id": account_id,
        "session_id": session_id,
        "intent": IntentType.UNKNOWN,
        "next_agent": None,
        "balance_result": None,
        "transaction_result": None,
        "fraud_result": None,
        "final_answer": None,
        "error": None,
        "retry_count": 0,
    }


@pytest.mark.parametrize(
    "query,expected_intent,expected_agent",
    [
        ("What is my balance?", IntentType.BALANCE, AgentName.BALANCE),
        ("Show me my transactions", IntentType.TRANSACTIONS, AgentName.TRANSACTION),
        ("Is there fraud on my account?", IntentType.FRAUD_ALERT, AgentName.FRAUD),
    ],
)
def test_supervisor_routes_correctly(
    mock_llm_supervisor, base_state, query, expected_intent, expected_agent
):
    mock_llm_supervisor.invoke.return_value = MagicMock(
        content=json.dumps({"intent": expected_intent, "next_agent": expected_agent})
    )

    state = {**base_state, "query": query}
    result = supervisor_node(state)

    assert result["intent"] == expected_intent
    assert result["next_agent"] == expected_agent
    assert result["error"] is None


def test_supervisor_sets_error_on_invalid_llm_response(mock_llm_supervisor, base_state):
    mock_llm_supervisor.invoke.return_value = MagicMock(content="not valid json")

    state = {**base_state, "query": "What is my balance?"}
    result = supervisor_node(state)

    assert result["error"] is not None
    assert result["next_agent"] is None
    assert result["retry_count"] == 1


def test_supervisor_sets_error_on_llm_exception(mock_llm_supervisor, base_state):
    mock_llm_supervisor.invoke.side_effect = Exception("LLM timeout")

    state = {**base_state, "query": "What is my balance?"}
    result = supervisor_node(state)

    assert result["error"] is not None
    assert "LLM timeout" in result["error"]
    assert result["retry_count"] == 1


def test_supervisor_increments_retry_count(mock_llm_supervisor, base_state):
    mock_llm_supervisor.invoke.side_effect = Exception("fail")

    state = {**base_state, "query": "test", "retry_count": 1}
    result = supervisor_node(state)

    assert result["retry_count"] == 2


def test_supervisor_appends_to_messages(mock_llm_supervisor, base_state):
    mock_llm_supervisor.invoke.return_value = MagicMock(
        content=json.dumps({"intent": "balance", "next_agent": "balance_agent"})
    )

    state = {**base_state, "query": "What is my balance?"}
    result = supervisor_node(state)

    assert len(result["messages"]) == 1
    assert result["messages"][0].content == "What is my balance?"
