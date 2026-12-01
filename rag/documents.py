"""Carga MD, JSON y PDF; IDs reproducibles y chunking de 650 tokens."""

import hashlib
import json
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from rag.config import ROOT


def load_chunks(directory: Path = ROOT / "data/documents") -> list[Document]:
    documents = []
    for path in sorted(directory.rglob("*")):
        if path.suffix.lower() not in {".md", ".json", ".pdf"}:
            continue
        source = path.relative_to(directory).as_posix()
        if path.suffix.lower() == ".pdf":
            pages = [
                (i + 1, p.extract_text() or "", []) for i, p in enumerate(PdfReader(path).pages)
            ]
        elif path.suffix.lower() == ".json":
            records = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(records, dict):
                records = [records]
            pages = [
                (r.get("page", 0), r["text"], r.get("categories", ["python"])) for r in records
            ]
        else:
            pages = [(0, path.read_text(encoding="utf-8"), ["python", path.stem])]
        for page, text, categories in pages:
            if text.strip():
                documents.append(
                    Document(
                        page_content=text,
                        metadata={
                            "document_id": source,
                            "source": source,
                            "page": page,
                            "categories": categories or ["python"],
                        },
                    )
                )
    splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        encoding_name="cl100k_base",
        chunk_size=650,
        chunk_overlap=100,
    )
    chunks = splitter.split_documents(documents)
    for i, chunk in enumerate(chunks):
        identity = f"{chunk.metadata['source']}:{chunk.metadata['page']}:{i}:{chunk.page_content}"
        chunk.metadata["chunk_id"] = hashlib.sha256(identity.encode()).hexdigest()
    if not chunks:
        raise ValueError(f"No se encontró texto en {directory}")
    return chunks


def corpus_revision(chunks: list[Document]) -> str:
    return hashlib.sha256("|".join(c.metadata["chunk_id"] for c in chunks).encode()).hexdigest()
