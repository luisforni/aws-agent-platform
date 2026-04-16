import os
import time
import uuid
from typing import Any

import httpx
import streamlit as st

os.environ.setdefault("ENVIRONMENT", "local")
os.environ.setdefault("LOCALSTACK_ENDPOINT", "http://localhost:4566")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "test")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "test")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")

st.set_page_config(
    page_title="Banking Intelligence Agent",
    page_icon="🏦",
    layout="wide",
)

PROVIDER_MODELS: dict[str, list[str]] = {
    "openai":    ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo"],
    "anthropic": ["claude-sonnet-4-6", "claude-opus-4-6", "claude-haiku-4-5-20251001"],
    "groq":      ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768"],
}

DEMO_ACCOUNTS = {
    "ACC001TEST Juan Pérez (Checking)": "ACC001TEST",
    "ACC002TEST María González (Savings)": "ACC002TEST",
    "ACC003TEST Carlos López (Checking)": "ACC003TEST",
}

SUGGESTED_QUERIES = [
    "¿Cuál es mi saldo actual?",
    "Mostrá mis últimos movimientos",
    "¿Hay actividad sospechosa en mi cuenta?",
    "¿Cuánto gasté este mes?",
    "What is my current balance?",
    "Are there any fraud alerts on my account?",
]

INTENT_LABELS = {
    "balance":      ("💰", "Balance Agent", "#1f77b4"),
    "transactions": ("📊", "Transaction Agent", "#2ca02c"),
    "fraud_alert":  ("🚨", "Fraud Agent", "#d62728"),
    "unknown":      ("🤖", "Supervisor", "#7f7f7f"),
}


def _get_ollama_models(base_url: str) -> list[str]:
    try:
        response = httpx.get(f"{base_url}/api/tags", timeout=2.0)
        data = response.json()
        return [m["name"] for m in data.get("models", [])]
    except Exception:
        return []


def apply_provider_settings(provider: str, model: str, api_key: str, ollama_url: str) -> None:
    from src.core.config import settings

    settings.llm_provider = provider  # type: ignore[assignment]
    settings.llm_model = model

    if provider == "openai" and api_key:
        settings.openai_api_key = api_key
    elif provider == "anthropic" and api_key:
        settings.anthropic_api_key = api_key
    elif provider == "groq" and api_key:
        settings.groq_api_key = api_key
    elif provider == "ollama":
        settings.ollama_base_url = ollama_url


def invoke_agent(query: str, account_id: str, session_id: str) -> dict[str, Any]:
    from src.graph.builder import build_graph
    from src.graph.state import AgentState

    initial_state = AgentState(
        messages=[],
        query=query,
        account_id=account_id,
        session_id=session_id,
        intent="unknown",
        next_agent=None,
        balance_result=None,
        transaction_result=None,
        fraud_result=None,
        final_answer=None,
        error=None,
        retry_count=0,
    )

    start = time.monotonic()
    graph = build_graph()
    final_state = graph.invoke(initial_state)
    elapsed_ms = int((time.monotonic() - start) * 1000)

    return {
        "answer": final_state.get("final_answer") or "No answer generated.",
        "intent": final_state.get("intent", "unknown"),
        "agent_used": final_state.get("next_agent") or "supervisor",
        "error": final_state.get("error"),
        "execution_time_ms": elapsed_ms,
        "session_id": session_id,
    }


def render_sidebar() -> tuple[str, str, str, str]:
    with st.sidebar:
        st.title("⚙️ Configuration")

        provider = st.selectbox(
            "LLM Provider",
            options=[*PROVIDER_MODELS.keys(), "ollama"],
            index=0,
            help="Select the LLM provider to use for all agents",
        )

        api_key = ""
        ollama_url = "http://localhost:11434"

        if provider == "ollama":
            ollama_url = st.text_input(
                "Ollama URL",
                value="http://localhost:11434",
            )
            installed = _get_ollama_models(ollama_url)
            if installed:
                model = st.selectbox("Model", options=installed)
            else:
                model = st.text_input(
                    "Model",
                    value="llama3.2",
                    help="Nombre exacto del modelo instalado. Ejecutá `ollama list` para ver los disponibles.",
                )
                st.warning("No se detectaron modelos. Verificá que Ollama esté corriendo.")
        else:
            model = st.selectbox(
                "Model",
                options=PROVIDER_MODELS[provider],
                index=0,
            )
            key_labels = {
                "openai":    "OpenAI API Key",
                "anthropic": "Anthropic API Key",
                "groq":      "Groq API Key",
            }
            api_key = st.text_input(
                key_labels[provider],
                type="password",
                value=os.environ.get(
                    {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY",
                     "groq": "GROQ_API_KEY"}[provider], ""
                ),
            )

        st.divider()

        st.subheader("Account")
        account_label = st.selectbox("Select account", options=list(DEMO_ACCOUNTS.keys()))

        st.divider()

        st.subheader("Quick queries")
        for q in SUGGESTED_QUERIES:
            if st.button(q, use_container_width=True, key=f"quick_{q}"):
                st.session_state["pending_query"] = q

        st.divider()

        if st.button("🗑️ Clear chat", use_container_width=True):
            st.session_state["messages"] = []
            st.session_state["session_id"] = str(uuid.uuid4())
            st.rerun()

        st.caption(f"Session: `{st.session_state.get('session_id', '')[:8]}...`")

    return provider, model, api_key, ollama_url, DEMO_ACCOUNTS[account_label]


def render_message(role: str, content: str, meta: dict | None = None) -> None:
    with st.chat_message(role):
        st.markdown(content)
        if meta and role == "assistant":
            intent = meta.get("intent", "unknown")
            icon, label, color = INTENT_LABELS.get(intent, INTENT_LABELS["unknown"])

            cols = st.columns([2, 2, 2, 3])
            cols[0].markdown(f"**Agent:** {icon} {label}")
            cols[1].markdown(f"**Intent:** `{intent}`")
            cols[2].markdown(f"**Time:** `{meta.get('execution_time_ms', 0)}ms`")

            if meta.get("error"):
                cols[3].error(f"⚠️ {meta['error']}")


def main() -> None:
    if "messages" not in st.session_state:
        st.session_state["messages"] = []
    if "session_id" not in st.session_state:
        st.session_state["session_id"] = str(uuid.uuid4())

    provider, model, api_key, ollama_url, account_id = render_sidebar()
    apply_provider_settings(provider, model, api_key, ollama_url)

    st.title("🏦 Banking Intelligence Agent")
    st.caption(
        "Multi-agent system powered by LangGraph · AWS Lambda · DynamoDB · SNS\n\n"
        f"Provider: **{provider}** · Model: **{model}** · Account: **{account_id}**"
    )

    for msg in st.session_state["messages"]:
        render_message(msg["role"], msg["content"], msg.get("meta"))

    if not st.session_state["messages"]:
        st.info(
            "Ask about your **account balance**, **transaction history**, "
            "or **fraud alerts**. Use the quick queries in the sidebar to get started."
        )

    pending = st.session_state.pop("pending_query", None)
    user_input = st.chat_input("Ask something about your account...") or pending

    if user_input:
        st.session_state["messages"].append({"role": "user", "content": user_input})
        render_message("user", user_input)

        with st.chat_message("assistant"):
            with st.spinner("Routing to the right agent..."):
                try:
                    result = invoke_agent(
                        query=user_input,
                        account_id=account_id,
                        session_id=st.session_state["session_id"],
                    )
                except Exception as exc:
                    result = {
                        "answer": f"An error occurred: {exc}",
                        "intent": "unknown",
                        "agent_used": "supervisor",
                        "error": str(exc),
                        "execution_time_ms": 0,
                        "session_id": st.session_state["session_id"],
                    }

            st.markdown(result["answer"])

            intent = result.get("intent", "unknown")
            icon, label, color = INTENT_LABELS.get(intent, INTENT_LABELS["unknown"])

            cols = st.columns([2, 2, 2, 3])
            cols[0].markdown(f"**Agent:** {icon} {label}")
            cols[1].markdown(f"**Intent:** `{intent}`")
            cols[2].markdown(f"**Time:** `{result.get('execution_time_ms', 0)}ms`")

            if result.get("error"):
                cols[3].error(f"⚠️ {result['error']}")

        st.session_state["messages"].append({
            "role": "assistant",
            "content": result["answer"],
            "meta": result,
        })


if __name__ == "__main__":
    main()
