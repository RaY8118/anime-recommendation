"""Build the shared Qdrant REST client without idle keepalive sockets."""

# Exposed as a module attribute so tests can monkeypatch it without importing
# qdrant_client at module load time.
QdrantClient = None


def build_qdrant_client(url: str | None, api_key: str | None):
    """REST-only client that closes sockets after each request.

    Railway puts a service to sleep after ~10 minutes with no outbound
    traffic. Pooled Qdrant connections emit TCP keepalives every few minutes,
    which restarts that timer. gRPC channels do the same, so REST is explicit.
    """
    import httpx

    global QdrantClient
    client_cls = QdrantClient
    if client_cls is None:
        from qdrant_client import QdrantClient as client_cls

    return client_cls(
        url=url,
        api_key=api_key,
        prefer_grpc=False,
        limits=httpx.Limits(max_keepalive_connections=0),
    )
