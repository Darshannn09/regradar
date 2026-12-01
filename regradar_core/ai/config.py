"""RegRadar AI settings: one place to change models, thresholds, and search weights."""
import os
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(REPO_ROOT / ".env")

# Embeddings (free, local). EMBED_DIM must match VECTOR(FLOAT, 384) in sql/09_ai_tables.sql.
EMBED_MODEL = os.getenv("REGRADAR_EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
EMBED_DIM = 384

# Local LLMs served by Ollama (Cortex is blocked on our trial account).
LLM_MODEL = os.getenv("REGRADAR_LLM_MODEL", "qwen2.5:7b")         # summaries, answers, labels
SQL_MODEL = os.getenv("REGRADAR_SQL_MODEL", "qwen2.5-coder:7b")   # text-to-SQL, same as our eval
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")

# Hybrid search: score = w_vector * cosine + w_keyword * keyword share + w_industry * tag relevance
SEARCH_WEIGHTS = (0.65, 0.20, 0.15)

# If the best vector similarity is below this, the verifier answers "I'm not sure".
MIN_SEARCH_SCORE = float(os.getenv("REGRADAR_MIN_SEARCH_SCORE", "0.30"))
