"""Sentence embeddings with sentence-transformers (runs on the laptop, no API key)."""
import json
from functools import lru_cache

from .config import EMBED_DIM, EMBED_MODEL


@lru_cache(maxsize=1)
def model():
    from sentence_transformers import SentenceTransformer  # slow import, so only when needed
    return SentenceTransformer(EMBED_MODEL)


def embed(texts, batch_size=64):
    """Normalized vectors, so cosine similarity = dot product. Shape (n, EMBED_DIM)."""
    texts = list(texts)
    return model().encode(texts, batch_size=batch_size, normalize_embeddings=True,
                          show_progress_bar=len(texts) > 500)


def embed_one(text):
    return embed([text])[0]


def to_sql_vector(vec):
    """JSON text that SQL turns into a VECTOR with PARSE_JSON(x)::ARRAY::VECTOR(FLOAT, 384)."""
    assert len(vec) == EMBED_DIM, f"expected {EMBED_DIM} dims, got {len(vec)}"
    return json.dumps([round(float(x), 6) for x in vec])


VECTOR_PARAM_SQL = f"PARSE_JSON(%(qv)s)::ARRAY::VECTOR(FLOAT, {EMBED_DIM})"
