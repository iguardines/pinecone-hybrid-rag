from unittest.mock import Mock

import pytest
from langchain_classic.retrievers import EnsembleRetriever
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from evaluate import evaluate, metrics
from rag.config import ROOT
from rag.documents import corpus_revision, load_chunks
from rag.system import PineconeRetriever, RAGSystem


def test_metrics_do_not_inflate_duplicates():
    assert metrics(["a", "a", "b", "c", "d"], ["a", "b"]) == (0.4, 1.0)
    assert metrics([], ["a"]) == (0.0, 0.0)
    assert metrics(["a"], ["a", "b"]) == (0.2, 0.5)
    assert metrics(["b", "c", "d", "e", "f", "a"], ["a"]) == (0, 0)
    with pytest.raises(ValueError):
        metrics([], [])


def test_metadata_and_stable_ids():
    chunks = load_chunks()
    assert len(chunks) >= 10
    assert corpus_revision(chunks) == corpus_revision(load_chunks())
    for chunk in chunks:
        assert {"source", "page", "categories", "document_id", "chunk_id"} <= chunk.metadata.keys()


def test_json_and_markdown(tmp_path):
    (tmp_path / "a.json").write_text('[{"text":"Contenido técnico", "page":2}]')
    (tmp_path / "b.md").write_text("# Otro documento")
    docs = load_chunks(tmp_path)
    assert len(docs) == 2
    assert docs[0].metadata["page"] == 2


class FixedRetriever(BaseRetriever):
    docs: list[Document]

    def _get_relevant_documents(self, query, *, run_manager):
        return self.docs


def test_ensemble_and_source_deduplication():
    docs = [
        Document(page_content=str(i), metadata={"chunk_id": str(i), "document_id": str(i // 2)})
        for i in range(12)
    ]
    rag = RAGSystem.__new__(RAGSystem)
    rag.retriever = EnsembleRetriever(
        retrievers=[FixedRetriever(docs=docs), FixedRetriever(docs=list(reversed(docs)))],
        weights=[0.5, 0.5],
        id_key="chunk_id",
    )
    result = rag.retrieve("query")
    assert len(result) == 5
    assert len({d.metadata["document_id"] for d in result}) == 5


def test_vector_query_is_scoped():
    index, encoder = Mock(), Mock()
    encoder.embed_query.return_value = [0.1] * 1536
    index.query.return_value.matches = [Mock(metadata={"text": "texto", "source": "a.md"})]
    retriever = PineconeRetriever(index=index, encoder=encoder, namespace="tenant-a", revision="v1")
    assert retriever.invoke("consulta")[0].page_content == "texto"
    args = index.query.call_args.kwargs
    assert args["namespace"] == "tenant-a"
    assert args["filter"] == {"revision": {"$eq": "v1"}}
    assert len(args["vector"]) == 1536


def test_evaluation_with_controlled_results():
    import json

    cases = json.loads((ROOT / "data/golden_set.json").read_text())
    answers = {c["pregunta"]: c["documento_id_esperado"] for c in cases}

    def retrieve(query, k):
        return [Document(page_content="", metadata={"document_id": answers[query]})]

    result = evaluate(retrieve, ROOT / "data/golden_set.json")
    assert result["recall"] == 1
    assert result["precision"] == pytest.approx(0.2)
