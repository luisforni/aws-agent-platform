from unittest.mock import MagicMock, patch

import pytest

from src.core.models import FraudSeverity, IntentType
from src.agents.fraud_agent import fraud_node, RISK_SCORE_ALERT_THRESHOLD


@pytest.fixture
def base_state(account_id, session_id):
    return {
        "messages": [],
        "query": "Are there any suspicious transactions on my account?",
        "account_id": account_id,
        "session_id": session_id,
        "intent": IntentType.FRAUD_ALERT,
        "next_agent": "fraud_agent",
        "balance_result": None,
        "transaction_result": None,
        "fraud_result": None,
        "final_answer": None,
        "error": None,
        "retry_count": 0,
    }


def test_fraud_node_no_alerts(mock_llm_fraud, base_state, sample_transactions):
    with patch("src.agents.fraud_agent.DynamoDBService") as mock_db_cls, \
         patch("src.agents.fraud_agent.SNSService"), \
         patch("src.agents.fraud_agent.analyze_fraud_patterns") as mock_analyze:

        mock_db = MagicMock()
        mock_db.get_transactions.return_value = sample_transactions
        mock_db_cls.return_value = mock_db
        mock_analyze.return_value = ([], 0.0)

        result = fraud_node(base_state)

    assert result["error"] is None
    assert result["fraud_result"] == []
    assert result["final_answer"] is not None


def test_fraud_node_with_alerts_publishes_sns(
    mock_llm_fraud, base_state, sample_transactions, sample_fraud_alert
):
    with patch("src.agents.fraud_agent.DynamoDBService") as mock_db_cls, \
         patch("src.agents.fraud_agent.SNSService") as mock_sns_cls, \
         patch("src.agents.fraud_agent.analyze_fraud_patterns") as mock_analyze:

        mock_db = MagicMock()
        mock_db.get_transactions.return_value = sample_transactions
        mock_db_cls.return_value = mock_db

        mock_sns = MagicMock()
        mock_sns_cls.return_value = mock_sns

        mock_analyze.return_value = ([sample_fraud_alert], 0.8)

        result = fraud_node(base_state)

    assert result["error"] is None
    assert len(result["fraud_result"]) == 1
    mock_sns.publish_fraud_alert.assert_called_once_with(sample_fraud_alert)


def test_fraud_node_below_threshold_does_not_publish_sns(
    mock_llm_fraud, base_state, sample_transactions, sample_fraud_alert
):
    with patch("src.agents.fraud_agent.DynamoDBService") as mock_db_cls, \
         patch("src.agents.fraud_agent.SNSService") as mock_sns_cls, \
         patch("src.agents.fraud_agent.analyze_fraud_patterns") as mock_analyze:

        mock_db = MagicMock()
        mock_db.get_transactions.return_value = sample_transactions
        mock_db_cls.return_value = mock_db

        mock_sns = MagicMock()
        mock_sns_cls.return_value = mock_sns

        below_threshold = RISK_SCORE_ALERT_THRESHOLD - 0.1
        mock_analyze.return_value = ([sample_fraud_alert], below_threshold)

        result = fraud_node(base_state)

    mock_sns.publish_fraud_alert.assert_not_called()


def test_fraud_node_sns_failure_does_not_propagate(
    mock_llm_fraud, base_state, sample_transactions, sample_fraud_alert
):
    with patch("src.agents.fraud_agent.DynamoDBService") as mock_db_cls, \
         patch("src.agents.fraud_agent.SNSService") as mock_sns_cls, \
         patch("src.agents.fraud_agent.analyze_fraud_patterns") as mock_analyze:

        mock_db = MagicMock()
        mock_db.get_transactions.return_value = sample_transactions
        mock_db_cls.return_value = mock_db

        mock_sns = MagicMock()
        mock_sns.publish_fraud_alert.side_effect = Exception("SNS unavailable")
        mock_sns_cls.return_value = mock_sns

        mock_analyze.return_value = ([sample_fraud_alert], 0.9)

        result = fraud_node(base_state)

    assert result["error"] is None


def test_fraud_node_sets_error_on_db_exception(base_state):
    with patch("src.agents.fraud_agent.DynamoDBService") as mock_db_cls, \
         patch("src.agents.fraud_agent.SNSService"):

        mock_db = MagicMock()
        mock_db.get_transactions.side_effect = Exception("DB failure")
        mock_db_cls.return_value = mock_db

        result = fraud_node(base_state)

    assert result["error"] is not None
    assert result["retry_count"] == 1
