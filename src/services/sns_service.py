import json

import boto3

from src.core.config import settings
from src.core.exceptions import SNSError
from src.core.models import FraudAlert


class SNSService:
    def __init__(self) -> None:
        kwargs: dict = {"region_name": settings.aws_region}
        if settings.aws_endpoint_url:
            kwargs["endpoint_url"] = settings.aws_endpoint_url

        self._client = boto3.client("sns", **kwargs)

    def publish_fraud_alert(self, alert: FraudAlert) -> str:
        message = {
            "alert_id": alert.alert_id,
            "account_id": alert.account_id,
            "severity": alert.severity,
            "pattern": alert.pattern,
            "flagged_transaction_ids": alert.flagged_transaction_ids,
            "detected_at": alert.detected_at.isoformat(),
            "details": alert.details,
        }

        try:
            response = self._client.publish(
                TopicArn=settings.fraud_alerts_topic_arn,
                Message=json.dumps(message),
                Subject=f"[FRAUD ALERT] {alert.severity.upper()} — Account {alert.account_id}",
                MessageAttributes={
                    "severity": {"DataType": "String", "StringValue": alert.severity},
                    "pattern": {"DataType": "String", "StringValue": alert.pattern},
                },
            )
            return response["MessageId"]
        except Exception as exc:
            raise SNSError(f"Failed to publish fraud alert {alert.alert_id}: {exc}") from exc
