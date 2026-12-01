"""Configuración explícita: un namespace obligatorio y una dimensión fija."""

import os
import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
MODEL = "text-embedding-3-small"
DIMENSION = 1536


@dataclass(frozen=True)
class Settings:
    pinecone_key: str
    openai_key: str
    index_name: str
    namespace: str
    cloud: str
    region: str


def settings(*, embeddings: bool = True) -> Settings:
    load_dotenv(ROOT / ".env")
    required = ["PINECONE_API_KEY", "INDEX_NAME", "PINECONE_NAMESPACE"]
    if embeddings:
        required.append("OPENAI_API_KEY")
    missing = [key for key in required if not os.getenv(key, "").strip()]
    if missing:
        raise ValueError("Configurar en .env: " + ", ".join(missing))
    for key in ("INDEX_NAME", "PINECONE_NAMESPACE"):
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,44}", os.environ[key]):
            raise ValueError(f"{key}: usar 1 a 45 caracteres minúsculos, dígitos o guiones")
    return Settings(
        os.environ["PINECONE_API_KEY"],
        os.getenv("OPENAI_API_KEY", ""),
        os.environ["INDEX_NAME"],
        os.environ["PINECONE_NAMESPACE"],
        os.getenv("PINECONE_CLOUD", "aws"),
        os.getenv("PINECONE_REGION", "us-east-1"),
    )
