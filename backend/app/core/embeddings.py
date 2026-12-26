import os
from functools import lru_cache


@lru_cache(maxsize=1)
def get_embeddings():
    """Return a shared embeddings client, created on first use."""
    import httpx
    from langchain_openai import OpenAIEmbeddings

    # Long-lived client: don't leave idle OpenRouter sockets behind either, for
    # the same Railway outbound-idle reason as the Qdrant client.
    return OpenAIEmbeddings(
        model="baai/bge-m3",
        base_url="https://openrouter.ai/api/v1",
        api_key=os.environ.get("OPENROUTER_API_KEY"),
        check_embedding_ctx_length=False,
        http_client=httpx.Client(limits=httpx.Limits(max_keepalive_connections=0)),
    )


async def generate_embeddings(text: str) -> list[float] | None:
    try:
        embedding = get_embeddings().embed_query(text)

        if embedding:
            return embedding

        print("No embedding returned.")
        return None

    except Exception as e:
        print("Error generating embedding:", e)
        return None
