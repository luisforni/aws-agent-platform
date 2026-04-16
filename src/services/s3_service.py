import json
from datetime import datetime, timezone

import boto3

from src.core.config import settings
from src.core.exceptions import S3Error


class S3Service:
    def __init__(self) -> None:
        kwargs: dict = {"region_name": settings.aws_region}
        if settings.aws_endpoint_url:
            kwargs["endpoint_url"] = settings.aws_endpoint_url

        self._client = boto3.client("s3", **kwargs)

    def log_agent_invocation(
        self,
        session_id: str,
        account_id: str,
        query: str,
        answer: str,
        intent: str,
        agent_used: str,
        execution_time_ms: int,
    ) -> str:
        now = datetime.now(timezone.utc)
        key = f"audit/{now.strftime('%Y/%m/%d')}/{session_id}.json"

        payload = {
            "session_id": session_id,
            "account_id": account_id,
            "query": query,
            "answer": answer,
            "intent": intent,
            "agent_used": agent_used,
            "execution_time_ms": execution_time_ms,
            "timestamp": now.isoformat(),
        }

        try:
            self._client.put_object(
                Bucket=settings.audit_logs_bucket,
                Key=key,
                Body=json.dumps(payload, ensure_ascii=False),
                ContentType="application/json",
            )
            return key
        except Exception as exc:
            raise S3Error(f"Failed to write audit log for session {session_id}: {exc}") from exc
