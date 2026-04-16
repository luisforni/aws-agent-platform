import json
from unittest.mock import MagicMock, patch

import pytest

from src.handlers.api_handler import lambda_handler


@pytest.fixture
def balance_event(account_id):
    return {
        "body": json.dumps({
            "query": "What is my current balance?",
            "account_id": account_id,
        })
    }


@pytest.fixture
def transaction_event(account_id):
    return {
        "body": json.dumps({
            "query": "Show me my recent transactions",
            "account_id": account_id,
        })
    }


@pytest.fixture
def fraud_event(account_id):
    return {
        "body": json.dumps({
            "query": "Are there suspicious transactions on my account?",
            "account_id": account_id,
        })
    }


@pytest.fixture
def mock_graph_balance(sample_account):
    with patch("src.handlers.api_handler.graph") as mock_graph, \
         patch("src.handlers.api_handler.S3Service"):

        mock_graph.invoke.return_value = {
            "intent": "balance",
            "next_agent": "balance_agent",
            "final_answer": "Your balance is $125,000.50 ARS.",
            "error": None,
            "messages": [],
        }
        yield mock_graph


@pytest.fixture
def mock_graph_transaction(sample_transactions):
    with patch("src.handlers.api_handler.graph") as mock_graph, \
         patch("src.handlers.api_handler.S3Service"):

        mock_graph.invoke.return_value = {
            "intent": "transactions",
            "next_agent": "transaction_agent",
            "final_answer": "You had 5 transactions in the last 30 days.",
            "error": None,
            "messages": [],
        }
        yield mock_graph


@pytest.fixture
def mock_graph_fraud(sample_fraud_alert):
    with patch("src.handlers.api_handler.graph") as mock_graph, \
         patch("src.handlers.api_handler.S3Service"):

        mock_graph.invoke.return_value = {
            "intent": "fraud_alert",
            "next_agent": "fraud_agent",
            "final_answer": "Suspicious activity detected. Please contact your bank.",
            "error": None,
            "messages": [],
        }
        yield mock_graph


def test_balance_query_returns_200(mock_graph_balance, balance_event):
    response = lambda_handler(balance_event, {})

    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert body["intent"] == "balance"
    assert "balance" in body["answer"].lower()


def test_transaction_query_returns_200(mock_graph_transaction, transaction_event):
    response = lambda_handler(transaction_event, {})

    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert body["intent"] == "transactions"


def test_fraud_query_returns_200(mock_graph_fraud, fraud_event):
    response = lambda_handler(fraud_event, {})

    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert body["intent"] == "fraud_alert"
    assert "contact" in body["answer"].lower()


def test_response_has_session_id(mock_graph_balance, balance_event):
    response = lambda_handler(balance_event, {})

    body = json.loads(response["body"])
    assert "session_id" in body
    assert body["session_id"] != ""


def test_session_id_is_preserved_when_provided(mock_graph_balance, account_id):
    custom_session = "SESSION-ABC-123"
    event = {
        "body": json.dumps({
            "query": "What is my balance?",
            "account_id": account_id,
            "session_id": custom_session,
        })
    }

    response = lambda_handler(event, {})

    body = json.loads(response["body"])
    assert body["session_id"] == custom_session


def test_invalid_body_returns_400():
    event = {"body": "not json at all {{{"}

    response = lambda_handler(event, {})

    assert response["statusCode"] == 400


def test_missing_account_id_returns_400():
    event = {"body": json.dumps({"query": "What is my balance?"})}

    response = lambda_handler(event, {})

    assert response["statusCode"] == 400


def test_invalid_account_id_format_returns_400():
    event = {
        "body": json.dumps({
            "query": "What is my balance?",
            "account_id": "invalid account id!",
        })
    }

    response = lambda_handler(event, {})

    assert response["statusCode"] == 400


def test_empty_query_returns_400(account_id):
    event = {
        "body": json.dumps({
            "query": "",
            "account_id": account_id,
        })
    }

    response = lambda_handler(event, {})

    assert response["statusCode"] == 400


def test_graph_exception_returns_500(account_id):
    with patch("src.handlers.api_handler.graph") as mock_graph, \
         patch("src.handlers.api_handler.S3Service"):

        mock_graph.invoke.side_effect = Exception("Graph crashed")

        event = {
            "body": json.dumps({
                "query": "What is my balance?",
                "account_id": account_id,
            })
        }

        response = lambda_handler(event, {})

    assert response["statusCode"] == 500
    body = json.loads(response["body"])
    assert "error" in body


def test_response_includes_execution_time(mock_graph_balance, balance_event):
    response = lambda_handler(balance_event, {})

    body = json.loads(response["body"])
    assert "execution_time_ms" in body
    assert body["execution_time_ms"] >= 0


def test_content_type_header_is_json(mock_graph_balance, balance_event):
    response = lambda_handler(balance_event, {})

    assert response["headers"]["Content-Type"] == "application/json"


def test_audit_log_failure_does_not_affect_response(account_id):
    with patch("src.handlers.api_handler.graph") as mock_graph, \
         patch("src.handlers.api_handler.S3Service") as mock_s3_cls:

        mock_graph.invoke.return_value = {
            "intent": "balance",
            "next_agent": "balance_agent",
            "final_answer": "Balance is OK.",
            "error": None,
            "messages": [],
        }

        mock_s3 = MagicMock()
        mock_s3.log_agent_invocation.side_effect = Exception("S3 unavailable")
        mock_s3_cls.return_value = mock_s3

        event = {
            "body": json.dumps({
                "query": "What is my balance?",
                "account_id": account_id,
            })
        }

        response = lambda_handler(event, {})

    assert response["statusCode"] == 200
