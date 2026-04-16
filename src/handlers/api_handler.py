import json
import logging
import time
import uuid
from typing import Any

from pydantic import ValidationError

from src.core.config import settings
from src.core.models import AgentRequest, AgentResponse
from src.graph.builder import graph
from src.graph.state import AgentState
from src.services.s3_service import S3Service

logging.basicConfig(level=settings.log_level)
logger = logging.getLogger(__name__)


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    start_time = time.monotonic()

    try:
        body = _parse_body(event)
        request = AgentRequest(**body)
    except (json.JSONDecodeError, ValidationError) as exc:
        return _response(400, {"error": str(exc)})

    session_id = request.session_id or str(uuid.uuid4())

    initial_state: AgentState = {
        "messages": [],
        "query": request.query,
        "account_id": request.account_id,
        "session_id": session_id,
        "intent": "unknown",
        "next_agent": None,
        "balance_result": None,
        "transaction_result": None,
        "fraud_result": None,
        "final_answer": None,
        "error": None,
        "retry_count": 0,
    }

    try:
        final_state = graph.invoke(initial_state)
    except Exception as exc:
        logger.exception("Graph invocation failed for session %s", session_id)
        return _response(500, {"error": "Internal server error", "session_id": session_id})

    execution_time_ms = int((time.monotonic() - start_time) * 1000)

    agent_response = AgentResponse(
        session_id=session_id,
        intent=final_state.get("intent", "unknown"),
        answer=final_state.get("final_answer") or "No answer generated.",
        data=None,
        agent_used=final_state.get("next_agent") or "supervisor",
        execution_time_ms=execution_time_ms,
    )

    _write_audit_log(agent_response, request)

    return _response(200, agent_response.model_dump(mode="json"))


def _parse_body(event: dict[str, Any]) -> dict:
    body = event.get("body", "{}")
    if isinstance(body, str):
        return json.loads(body)
    if isinstance(body, dict):
        return body
    return {}


def _write_audit_log(response: AgentResponse, request: AgentRequest) -> None:
    try:
        S3Service().log_agent_invocation(
            session_id=response.session_id,
            account_id=request.account_id,
            query=request.query,
            answer=response.answer,
            intent=response.intent,
            agent_used=response.agent_used,
            execution_time_ms=response.execution_time_ms,
        )
    except Exception:
        logger.warning("Audit log failed for session %s", response.session_id, exc_info=True)


def _response(status_code: int, body: dict) -> dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body, ensure_ascii=False),
    }
