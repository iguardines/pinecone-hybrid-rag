import json
import re
from typing import Any

from langchain_classic.retrievers import EnsembleRetriever
from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from rag.cloud import connect, embeddings
from rag.config import ROOT, settings


def tokenize(text: str) -> list[str]:
    return re.findall(r"[\w]+", text.casefold())


class PineconeRetriever(BaseRetriever):
    index: Any
    encoder: Any
    namespace: str
    revision: str
    k: int = 30

    def _get_relevant_documents(self, query: str, *, run_manager):
        response = self.index.query(
            vector=self.encoder.embed_query(query),
            top_k=self.k,
            namespace=self.namespace,
            include_metadata=True,
            filter={"revision": {"$eq": self.revision}},
        )
        return [
            Document(
                page_content=m.metadata["text"],
                metadata={k: v for k, v in m.metadata.items() if k != "text"},
            )
            for m in response.matches
        ]


class RAGSystem:
    """BM25 + Pinecone mediante RRF; devuelve fuentes únicas, hasta cinco."""

    def __init__(self):
        config = settings()
        path = ROOT / "artifacts" / f"{config.index_name}--{config.namespace}.json"
        if not path.exists():
            raise ValueError("Falta el snapshot BM25; ejecutar ingest.py en este equipo")
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        if (snapshot["index"], snapshot["namespace"]) != (config.index_name, config.namespace):
            raise ValueError("El snapshot no corresponde al índice/namespace")
        documents = [Document(**c) for c in snapshot["chunks"]]
        lexical = BM25Retriever.from_documents(documents, preprocess_func=tokenize, k=30)
        semantic = PineconeRetriever(
            index=connect(config),
            encoder=embeddings(config),
            namespace=config.namespace,
            revision=snapshot["revision"],
        )
        self.retriever = EnsembleRetriever(
            retrievers=[lexical, semantic], weights=[0.5, 0.5], id_key="chunk_id"
        )

    def retrieve(self, query: str, k: int = 5) -> list[Document]:
        if not query.strip() or k < 1:
            raise ValueError("Consulta no vacía y k positivo requeridos")
        results, seen = [], set()
        for doc in self.retriever.invoke(query):
            source = doc.metadata["document_id"]
            if source not in seen:
                results.append(doc)
                seen.add(source)
            if len(results) == k:
                break
        return results
