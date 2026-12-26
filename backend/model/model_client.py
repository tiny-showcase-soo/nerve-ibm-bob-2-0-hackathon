from __future__ import annotations

import os
import uuid
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import ToolErrorMiddleware
from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.memory import InMemorySaver

from model.agent_session import AgentSession

# Cache models by (agent_id, api_key) to avoid rebuilding on every sub-agent creation
model_cache: dict[tuple[int, str], BaseChatModel] = {}

PROVIDER_MAP = {
    1: ("ibm", "ibm/granite-3-3-8b-instruct"),
    2: ("groq", "openai/gpt-oss-120b"),
    3: ("anthropic", "claude-fable-5"),
    4: ("baseten", "moonshotai/Kimi-K2.6"),
    5: ("deepseek", "deepseek-chat"),
    6: ("deepseek", "deepseek-flash"),
    7: ("openrouter", "auto"),
}

# Model 1 runs IBM Granite through watsonx.ai. Clients send a combined
# credential string "apikey:project_id"; the URL is an optional env override.
WATSONX_AGENT_ID = 1
WATSONX_URL_ENV = "WATSONX_URL"
WATSONX_DEFAULT_URL = "https://us-south.ml.cloud.ibm.com"
WATSONX_MAX_NEW_TOKENS = 2048


def splitWatsonxCredentials(api_key: str) -> tuple[str, str]:
    """Split a client-supplied watsonx credential "apikey:project_id"."""
    apikey, sep, project_id = api_key.partition(":")
    apikey = apikey.strip()
    project_id = project_id.strip()
    if not sep or not apikey or not project_id:
        raise ValueError('watsonx credentials must use the format "apikey:project_id"')
    return apikey, project_id


def buildWatsonxModel(model_name: str, api_key: str) -> BaseChatModel:
    from langchain_ibm import ChatWatsonx

    apikey, project_id = splitWatsonxCredentials(api_key)
    url = os.getenv(WATSONX_URL_ENV, "").strip() or WATSONX_DEFAULT_URL
    return ChatWatsonx(
        model_id=model_name,
        apikey=apikey,
        project_id=project_id,
        url=url,
        params={"max_new_tokens": WATSONX_MAX_NEW_TOKENS},
    )


def initModel(agent_id: int, api_key: str) -> BaseChatModel:
    cache_key = (agent_id, api_key)
    if cache_key in model_cache:
        return model_cache[cache_key]

    if agent_id not in PROVIDER_MAP:
        raise ValueError(f"Invalid agent_id: {agent_id}")
    provider, model_name = PROVIDER_MAP[agent_id]

    if provider == "ibm":
        model = buildWatsonxModel(model_name, api_key)
    else:
        from langchain.chat_models import init_chat_model

        model = init_chat_model(model=model_name, model_provider=provider, api_key=api_key)

    model_cache[cache_key] = model
    return model


def toolErrorMiddleware() -> ToolErrorMiddleware:
    """Convert any tool exception into a string the model can recover from."""

    def on_error(exc: Exception, request: Any) -> str:
        return (
            f"Tool failed: {type(exc).__name__}: {exc}. "
            "Adjust inputs and retry once, or report the failure to the user and continue."
        )

    async def aon_error(exc: Exception, request: Any) -> str:
        return on_error(exc, request)

    return ToolErrorMiddleware(on_error=on_error, aon_error=aon_error)


def buildAgent(
    agent_id: int,
    api_key: str,
    tools: list[Any],
    system_prompt: str,
    thread_id: str | None = None,
) -> AgentSession:
    model = initModel(agent_id, api_key)
    checkpointer = InMemorySaver()
    tid = thread_id or str(uuid.uuid4())

    agent = create_agent(
        model=model,
        tools=tools,
        checkpointer=checkpointer,
        system_prompt=system_prompt,
        middleware=[toolErrorMiddleware()],
    )
    return AgentSession(agent=agent, thread_id=tid)
