"""Async OpenAI-compatible Embedding client (pure httpx, zero local PyTorch)."""

import math
import struct

import httpx

from app.llm.discovery import is_local_endpoint, resolve_effective_api_key


class EmbeddingClientError(Exception):
    """Raised when an OpenAI-compatible /embeddings request fails or is misconfigured."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def normalize_embeddings_url(base_url: str) -> str:
    """Normalize a provider base_url into its /embeddings endpoint without duplicating /v1."""
    cleaned = base_url.strip().rstrip("/")
    if not cleaned:
        cleaned = "https://api.openai.com/v1"
    if cleaned.endswith("/embeddings"):
        return cleaned
    if not cleaned.endswith("/v1") and is_local_endpoint(cleaned) and ":11434" in cleaned:
        cleaned = f"{cleaned}/v1"
    return f"{cleaned}/embeddings"


async def embed_texts(
    base_url: str,
    api_key: str,
    model: str,
    texts: list[str],
    timeout: float = 15.0,
) -> list[list[float]]:
    """Call POST {base_url}/embeddings for one or more texts and return float vectors."""
    if not texts:
        return []

    clean_model = model.strip()
    if not clean_model:
        raise EmbeddingClientError("Embedding model is not configured.")

    effective_key = resolve_effective_api_key(base_url, api_key)
    if not effective_key:
        raise EmbeddingClientError("Embedding API key is not configured for remote endpoint.")

    url = normalize_embeddings_url(base_url)
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {effective_key}",
    }
    payload = {"model": clean_model, "input": texts}

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, headers=headers, json=payload)
    except httpx.HTTPError as exc:
        raise EmbeddingClientError(f"Cannot reach embedding endpoint {url}: {exc}") from exc

    if resp.status_code >= 400:
        snippet = resp.text.strip().replace("\n", " ")[:180]
        detail = f": {snippet}" if snippet else ""
        raise EmbeddingClientError(f"Embedding endpoint returned HTTP {resp.status_code}{detail}")

    try:
        body = resp.json()
    except ValueError as exc:
        raise EmbeddingClientError("Invalid JSON returned from /embeddings endpoint.") from exc

    raw_data = body.get("data") if isinstance(body, dict) else None
    if not isinstance(raw_data, list) or not raw_data:
        raise EmbeddingClientError("Embedding endpoint returned empty data.")

    indexed_items: list[tuple[int, list[float]]] = []
    for pos, item in enumerate(raw_data):
        if not isinstance(item, dict):
            raise EmbeddingClientError("Malformed embedding item in response.")
        raw_vec = item.get("embedding")
        if not isinstance(raw_vec, list) or not raw_vec:
            raise EmbeddingClientError("Empty embedding vector returned by endpoint.")
        try:
            vec = [float(v) for v in raw_vec]
        except (TypeError, ValueError) as exc:
            raise EmbeddingClientError("Non-numeric value inside embedding vector.") from exc
        idx = int(item["index"]) if isinstance(item.get("index"), int) else pos
        indexed_items.append((idx, vec))

    indexed_items.sort(key=lambda pair: pair[0])
    vectors = [vec for _, vec in indexed_items]
    if len(vectors) != len(texts):
        raise EmbeddingClientError(
            f"Embedding count mismatch: expected {len(texts)}, got {len(vectors)}."
        )
    return vectors


def pack_vector(vec: list[float]) -> bytes:
    """Pack a list of floats into compact little-endian float32 bytes."""
    if not vec:
        return b""
    return struct.pack(f"<{len(vec)}f", *vec)


def unpack_vector(blob: bytes) -> list[float]:
    """Unpack little-endian float32 bytes into a list of floats."""
    if not blob or len(blob) % 4 != 0:
        return []
    dim = len(blob) // 4
    return list(struct.unpack(f"<{dim}f", blob))


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two equal-length vectors, guarding zero vectors."""
    if not a or len(a) != len(b):
        return 0.0
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for x, y in zip(a, b, strict=True):
        dot += x * y
        norm_a += x * x
        norm_b += y * y
    denom = math.sqrt(norm_a) * math.sqrt(norm_b)
    if denom == 0.0:
        return 0.0
    return dot / denom
