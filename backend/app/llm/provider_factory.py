from typing import TypeVar
from pydantic import BaseModel
from app.core.config import settings

T = TypeVar("T", bound=BaseModel)

def provider_name() -> str:
    if settings.llm_provider == "openai" and settings.openai_api_key:
        return "openai"
    if settings.llm_provider == "gemini" and settings.gemini_api_key:
        return "gemini"
    return "simulation"

def configured_model() -> str:
    provider = provider_name()
    if provider == "simulation": return "synthetic-agent"
    if provider == "gemini" and settings.llm_model == "gpt-4o-mini": return "gemini-2.0-flash"
    return settings.llm_model

def structured_model(schema: type[T]):
    provider = provider_name()
    if provider == "openai":
        from langchain_openai import ChatOpenAI
        model = ChatOpenAI(model=settings.llm_model, api_key=settings.openai_api_key, temperature=0.3)
        return model.with_structured_output(schema, include_raw=True)
    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        name = "gemini-2.0-flash" if settings.llm_model == "gpt-4o-mini" else settings.llm_model
        model = ChatGoogleGenerativeAI(model=name, google_api_key=settings.gemini_api_key, temperature=0.3)
        return model.with_structured_output(schema, include_raw=True)
    return None

async def generate_structured(schema: type[T], prompt: str, fallback: T) -> tuple[T, dict]:
    model = structured_model(schema)
    if model is None:
        return fallback, {"provider": "simulation", "model": "synthetic-agent", "tokens_in": 0, "tokens_out": 0}
    response = await model.ainvoke(prompt)
    result = response
    usage = getattr(response, "usage_metadata", None) or {}
    if isinstance(response, dict) and "parsed" in response:
        result = response["parsed"]
        raw = response.get("raw")
        usage = getattr(raw, "usage_metadata", None) or getattr(raw, "response_metadata", {}).get("token_usage", {}) or {}
    if not isinstance(result, schema):
        result = schema.model_validate(result)
    model_name = configured_model()
    return result, {"provider": provider_name(), "model": model_name, "tokens_in": int(usage.get("input_tokens", usage.get("prompt_tokens", 0))), "tokens_out": int(usage.get("output_tokens", usage.get("completion_tokens", 0)))}
