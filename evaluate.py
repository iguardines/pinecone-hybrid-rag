"""Evaluación a nivel de documento fuente; no se duplican aciertos por chunks."""

import argparse
import json
from pathlib import Path

from rag.config import ROOT


def metrics(retrieved: list[str], relevant: list[str], k: int = 5) -> tuple[float, float]:
    if k < 1 or not relevant:
        raise ValueError("k debe ser positivo y debe haber documentos relevantes")
    unique = list(dict.fromkeys(retrieved))[:k]
    hits = len(set(unique) & set(relevant))
    return hits / k, hits / len(set(relevant))


def evaluate(retrieve, benchmark: Path, k: int = 5):
    cases = json.loads(benchmark.read_text(encoding="utf-8"))
    if not cases:
        raise ValueError("Golden set vacío")
    rows = []
    for case in cases:
        ids = [d.metadata["document_id"] for d in retrieve(case["pregunta"], k)]
        relevant = case.get("documentos_relevantes", [case["documento_id_esperado"]])
        precision, recall = metrics(ids, relevant, k)
        rows.append(
            {
                "pregunta": case["pregunta"],
                "recuperados": ids,
                "precision": precision,
                "recall": recall,
            }
        )
        print(f"{case['pregunta']}\n  P@{k}={precision:.3f} R@{k}={recall:.3f}; {ids}")
    result = {
        "k": k,
        "preguntas": len(rows),
        "precision": sum(r["precision"] for r in rows) / len(rows),
        "recall": sum(r["recall"] for r in rows) / len(rows),
        "detalle": rows,
    }
    print(
        f"\nPromedio macro — Precision@{k}: {result['precision']:.3f}; "
        f"Recall@{k}: {result['recall']:.3f}"
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--golden", type=Path, default=ROOT / "data/golden_set.json")
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/evaluation.json")
    args = parser.parse_args()
    from rag.system import RAGSystem

    report = evaluate(RAGSystem().retrieve, args.golden)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
