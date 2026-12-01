"""Upsert por lotes, metadata completa y snapshot local para BM25."""

import argparse
import json
import time
from pathlib import Path

from rag.cloud import connect, embeddings
from rag.config import ROOT, settings
from rag.documents import corpus_revision, load_chunks


def ingest(directory: Path):
    config = settings()
    chunks = load_chunks(directory)
    revision = corpus_revision(chunks)
    index = connect(config)
    encoder = embeddings(config)
    for start in range(0, len(chunks), 64):
        batch = chunks[start : start + 64]
        vectors = encoder.embed_documents([c.page_content for c in batch])
        index.upsert(
            namespace=config.namespace,
            vectors=[
                {
                    "id": revision + "-" + c.metadata["chunk_id"],
                    "values": vector,
                    "metadata": {**c.metadata, "text": c.page_content, "revision": revision},
                }
                for c, vector in zip(batch, vectors, strict=True)
            ],
        )
    # Pinecone es eventualmente consistente: comprobar TODOS los IDs antes de publicar el snapshot.
    deadline = time.monotonic() + 120
    while True:
        visible = 0
        for start in range(0, len(chunks), 100):
            ids = [revision + "-" + c.metadata["chunk_id"] for c in chunks[start : start + 100]]
            visible += len(index.fetch(ids=ids, namespace=config.namespace).vectors)
        if visible == len(chunks):
            break
        if time.monotonic() >= deadline:
            raise TimeoutError("Ingesta enviada pero aún no visible; volver a ejecutar ingest.py")
        time.sleep(2)
    artifact = ROOT / "artifacts" / f"{config.index_name}--{config.namespace}.json"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "index": config.index_name,
        "namespace": config.namespace,
        "revision": revision,
        "chunks": [c.model_dump() for c in chunks],
    }
    temporary = artifact.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    temporary.replace(artifact)
    print(f"Ingestados {len(chunks)} chunks; namespace={config.namespace}; snapshot={artifact}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--documents", type=Path, default=ROOT / "data/documents")
    ingest(parser.parse_args().documents)
