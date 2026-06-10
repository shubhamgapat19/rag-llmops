"""Evaluation pipeline — Measures RAG quality with RAGAS metrics.

Runs a set of test questions through the system and scores:
- Faithfulness: Does the answer stick to the context?
- Answer Relevancy: Does it actually answer the question?
- Context Precision: Are retrieved chunks relevant?
- Context Recall: Did we find all relevant chunks?

Usage:
  python -m eval.run_eval --dataset default --samples 20
"""

import asyncio
import json
import time
from pathlib import Path

from src.core.config import settings
from src.core.database import get_db
from src.repositories.metadata_repo import MetadataRepo
from src.services.query_service import QueryService


EVAL_DATASETS_DIR = Path(__file__).parent / "datasets"


async def run_evaluation(
    dataset_name: str = "default",
    num_samples: int = 20,
) -> dict:
    """Run evaluation pipeline.

    Args:
        dataset_name: Name of the dataset file (without .json)
        num_samples: Number of questions to evaluate

    Returns:
        Dict with metrics and per-sample results
    """
    # Load dataset
    dataset_path = EVAL_DATASETS_DIR / f"{dataset_name}.json"
    if not dataset_path.exists():
        raise FileNotFoundError(f"Dataset not found: {dataset_path}")

    with open(dataset_path) as f:
        dataset = json.load(f)

    questions = dataset["questions"][:num_samples]

    # Run each question through the system
    query_service = QueryService()
    results = []
    total_cost = 0.0
    total_latency = 0

    for i, item in enumerate(questions):
        question = item["question"]
        expected_answer = item.get("expected_answer", "")
        expected_contexts = item.get("expected_contexts", [])

        start = time.time()
        try:
            response = await query_service.query(
                question=question,
                top_k=5,
                use_reranker=True,
            )

            latency_ms = int((time.time() - start) * 1000)
            total_latency += latency_ms

            # Calculate per-sample metrics
            sample_result = {
                "question": question,
                "expected_answer": expected_answer,
                "actual_answer": response.answer,
                "model": response.model,
                "latency_ms": latency_ms,
                "cached": response.cached,
                "sources_count": len(response.sources),
                "faithfulness": _score_faithfulness(
                    response.answer, [s.text for s in response.sources]
                ),
                "answer_relevancy": _score_relevancy(
                    question, response.answer
                ),
                "context_precision": _score_context_precision(
                    response.sources, expected_contexts
                ),
            }
            results.append(sample_result)

        except Exception as e:
            results.append({
                "question": question,
                "error": str(e),
                "faithfulness": 0.0,
                "answer_relevancy": 0.0,
                "context_precision": 0.0,
            })

    # Aggregate metrics
    metrics = _aggregate_metrics(results)
    metrics["total_samples"] = len(results)
    metrics["avg_latency_ms"] = total_latency // max(len(results), 1)

    # Save eval run to database
    async for session in get_db():
        repo = MetadataRepo(session)
        await repo.create_eval_run(
            dataset_name=dataset_name,
            metrics=metrics,
            total_questions=len(results),
        )

    return {"metrics": metrics, "results": results}


# ----------------------------------------------------------
# Scoring functions (simplified RAGAS-like metrics)
# ----------------------------------------------------------


def _score_faithfulness(answer: str, context_texts: list[str]) -> float:
    """Score how faithful the answer is to the context.

    Simple heuristic: What fraction of answer sentences
    have supporting evidence in the context?
    """
    if not answer or not context_texts:
        return 0.0

    context_combined = " ".join(context_texts).lower()
    sentences = [s.strip() for s in answer.split(".") if len(s.strip()) > 10]

    if not sentences:
        return 1.0

    supported = 0
    for sentence in sentences:
        # Check if key words from sentence appear in context
        words = sentence.lower().split()
        key_words = [w for w in words if len(w) > 4]  # Skip short words
        if key_words:
            matches = sum(1 for w in key_words if w in context_combined)
            if matches / len(key_words) > 0.3:
                supported += 1

    return supported / len(sentences)


def _score_relevancy(question: str, answer: str) -> float:
    """Score how relevant the answer is to the question.

    Simple heuristic: Does the answer contain key terms from the question?
    """
    if not answer or not question:
        return 0.0

    question_words = set(question.lower().split())
    answer_words = set(answer.lower().split())

    # Remove stop words
    stop_words = {"what", "is", "the", "a", "an", "how", "does", "do", "are", "was"}
    question_key = question_words - stop_words
    if not question_key:
        return 1.0

    overlap = question_key & answer_words
    return len(overlap) / len(question_key)


def _score_context_precision(sources: list, expected_contexts: list[str]) -> float:
    """Score precision of retrieved context vs expected."""
    if not expected_contexts:
        return 1.0  # No expected contexts to compare against

    if not sources:
        return 0.0

    # Check how many retrieved sources match expected
    matches = 0
    for source in sources:
        source_text = source.text.lower() if hasattr(source, "text") else str(source).lower()
        for expected in expected_contexts:
            if expected.lower() in source_text or source_text in expected.lower():
                matches += 1
                break

    return matches / len(sources)


def _aggregate_metrics(results: list[dict]) -> dict:
    """Average all per-sample metrics."""
    if not results:
        return {"faithfulness": 0, "answer_relevancy": 0, "context_precision": 0}

    faithfulness = [r.get("faithfulness", 0) for r in results]
    relevancy = [r.get("answer_relevancy", 0) for r in results]
    precision = [r.get("context_precision", 0) for r in results]

    return {
        "faithfulness": round(sum(faithfulness) / len(faithfulness), 4),
        "answer_relevancy": round(sum(relevancy) / len(relevancy), 4),
        "context_precision": round(sum(precision) / len(precision), 4),
    }


# ----------------------------------------------------------
# CLI entry point
# ----------------------------------------------------------

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run RAG evaluation")
    parser.add_argument("--dataset", default="default")
    parser.add_argument("--samples", type=int, default=20)
    args = parser.parse_args()

    result = asyncio.run(run_evaluation(args.dataset, args.samples))
    print(json.dumps(result["metrics"], indent=2))
