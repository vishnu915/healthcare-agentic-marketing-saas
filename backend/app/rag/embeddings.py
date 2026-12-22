import hashlib
import re
import math

from app.core.config import settings
from app.llm.provider_factory import provider_name

DIMENSIONS = 128

def local_embedding(text: str) -> list[float]:
    """Deterministic local hashed-token vector for offline synthetic mode."""
    vector = [0.0] * DIMENSIONS
    tokens = re.findall(r"[a-z0-9]+", text.casefold())
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % DIMENSIONS
        vector[index] += 1.0 if digest[4] % 2 else -1.0
    norm = math.sqrt(sum(item * item for item in vector)) or 1.0
    return [item / norm for item in vector]

async def embed_documents(texts: list[str]) -> list[list[float]]:
    provider = provider_name()
    if provider == "openai":
        from langchain_openai import OpenAIEmbeddings
        embeddings = OpenAIEmbeddings(model=settings.embedding_model, api_key=settings.openai_api_key, dimensions=DIMENSIONS)
        return await embeddings.aembed_documents(texts)
    if provider == "gemini":
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=settings.gemini_api_key)
        response = await client.aio.models.embed_content(model="gemini-embedding-001", contents=texts, config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT", output_dimensionality=DIMENSIONS))
        return [item.values for item in (response.embeddings or [])]
    return [local_embedding(text) for text in texts]

async def embed_query(text: str) -> list[float]:
    if provider_name() == "gemini":
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=settings.gemini_api_key)
        response = await client.aio.models.embed_content(model="gemini-embedding-001", contents=text, config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY", output_dimensionality=DIMENSIONS))
        return list(response.embeddings[0].values)
    return (await embed_documents([text]))[0]
