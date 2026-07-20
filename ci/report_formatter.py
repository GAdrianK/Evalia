"""Module formatting LLM evaluation results into clean, modern GitHub Markdown PR reports."""

from typing import Any, Dict, List


def format_markdown_report(
    results: List[Dict[str, Any]],
    min_faithfulness: float,
    min_relevance: float,
    total_cost_usd: float = 0.0,
    total_latency_seconds: float = 0.0,
) -> str:
    """Format evaluation results into a clean GitHub Markdown PR comment.

    Args:
        results: List of single evaluation result dictionaries.
        min_faithfulness: Required minimum threshold for Faithfulness score.
        min_relevance: Required minimum threshold for Answer Relevance score.
        total_cost_usd: Total accumulated LLM API cost in USD.
        total_latency_seconds: Total execution latency.

    Returns:
        String containing formatted Markdown report for GitHub PR comments.
    """
    total_items = len(results)
    if total_items == 0:
        return "### ⚠️ No evaluation results available."

    # Compute average scores
    faithfulness_scores = [
        item.get("metrics", {}).get("faithfulness", {}).get("score", 0.0)
        for item in results
    ]
    relevance_scores = [
        item.get("metrics", {}).get("answer_relevance", {}).get("score", 0.0)
        for item in results
    ]

    avg_faithfulness = sum(faithfulness_scores) / total_items if total_items > 0 else 0.0
    avg_relevance = sum(relevance_scores) / total_items if total_items > 0 else 0.0

    faithfulness_passed = avg_faithfulness >= min_faithfulness
    relevance_passed = avg_relevance >= min_relevance
    overall_passed = faithfulness_passed and relevance_passed

    status_icon = "🟢" if overall_passed else "🔴"
    status_label = "PASSED" if overall_passed else "FAILED"

    # Header
    md = [
        f"## {status_icon} RAG Quality Gate Status: **{status_label}**",
        "",
        "Automated LLM-as-a-Judge quality evaluation report for this Pull Request.",
        "",
        "### 📊 Metrics Summary",
        "",
        "| Metric | Obtained Score | Required Threshold | Status |",
        "| :--- | :---: | :---: | :---: |",
        f"| **Faithfulness (Anti-Hallucination)** | `{avg_faithfulness:.4f}` ({avg_faithfulness * 100:.1f}%) | `{min_faithfulness:.4f}` ({min_faithfulness * 100:.1f}%) | {'✅ PASSED' if faithfulness_passed else '❌ FAILED'} |",
        f"| **Answer Relevance** | `{avg_relevance:.4f}` ({avg_relevance * 100:.1f}%) | `{min_relevance:.4f}` ({min_relevance * 100:.1f}%) | {'✅ PASSED' if relevance_passed else '❌ FAILED'} |",
        "",
        "### ⚙️ Execution Metadata",
        "",
        f"- **Evaluated Triplets**: `{total_items}`",
        f"- **Total Latency**: `{total_latency_seconds:.2f}s`",
        f"- **Total LLM Budget Consumed**: `${total_cost_usd:.6f} USD`",
        f"- **Engine**: `gpt-4o-mini` (LLM-as-a-Judge)",
        "",
    ]

    # Debugging Section: Top 3 Worst Triplets
    sorted_results = sorted(
        results,
        key=lambda x: x.get("metrics", {}).get("faithfulness", {}).get("score", 1.0),
    )
    worst_triplets = sorted_results[:3]

    md.extend([
        "### 🔍 Debugging: Worst Performing Triplets",
        "",
        "| # | Question | Faithfulness | Relevance | Judge Verdict / Reason |",
        "| :---: | :--- | :---: | :---: | :--- |",
    ])

    for idx, item in enumerate(worst_triplets, start=1):
        q = item.get("input", {}).get("question", "N/A")
        if len(q) > 60:
            q = q[:57] + "..."

        faith = item.get("metrics", {}).get("faithfulness", {}).get("score", 0.0)
        rel = item.get("metrics", {}).get("answer_relevance", {}).get("score", 0.0)

        # Extract judge reason summary
        verdicts = (
            item.get("metrics", {})
            .get("faithfulness", {})
            .get("reasoning", {})
            .get("verdicts", [])
        )
        reasons = [v.get("reason", "") for v in verdicts if not v.get("verdict", True)]
        reason_str = "; ".join(reasons) if reasons else "All statements supported by context."
        if len(reason_str) > 80:
            reason_str = reason_str[:77] + "..."

        faith_status = "🟢" if faith >= min_faithfulness else "🔴"
        md.append(f"| {idx} | `{q}` | {faith_status} `{faith:.2f}` | `{rel:.2f}` | {reason_str} |")

    md.extend([
        "",
        "---",
        "*Report generated automatically by LLM EVAL.STUDIO CI/CD Runner*",
    ])

    return "\n".join(md)
