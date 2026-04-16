import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ.setdefault("ENVIRONMENT", "local")
os.environ.setdefault("LOCALSTACK_ENDPOINT", "http://localhost:4566")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "test")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "test")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")

from src.handlers.api_handler import lambda_handler


def run(account_id: str, query: str, session_id: str | None = None) -> None:
    event = {
        "body": json.dumps({
            "query": query,
            "account_id": account_id,
            **({"session_id": session_id} if session_id else {}),
        })
    }

    print(f"\nQuery    : {query}")
    print(f"Account  : {account_id}")
    print("-" * 60)

    start = time.monotonic()
    response = lambda_handler(event, {})
    elapsed = (time.monotonic() - start) * 1000

    body = json.loads(response["body"])
    status = response["statusCode"]

    print(f"Status   : {status}")

    if status == 200:
        print(f"Intent   : {body.get('intent')}")
        print(f"Agent    : {body.get('agent_used')}")
        print(f"Time     : {body.get('execution_time_ms')}ms (total: {elapsed:.0f}ms)")
        print(f"\nAnswer:\n{body.get('answer')}")
    else:
        print(f"Error    : {body.get('error')}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the banking agent locally")
    parser.add_argument("--account", default="ACC001TEST", help="Account ID")
    parser.add_argument("--query", default="What is my current balance?", help="User query")
    parser.add_argument("--session", default=None, help="Session ID (optional)")
    args = parser.parse_args()

    run(account_id=args.account, query=args.query, session_id=args.session)


if __name__ == "__main__":
    main()
