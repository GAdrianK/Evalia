"""Standalone CLI runner executing automated RAG quality gate evaluations against FastAPI.

Parses command line arguments, posts test datasets, polls job completion, generates Markdown PR reports,
and returns exit code 0 (Pass) or 1 (Quality Gate Failure).
"""

import argparse
import json
import os
import sys
import time
from typing import Any, Dict, List
import httpx

# Import report formatter from ci module
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from ci.report_formatter import format_markdown_report


def parse_args():
    parser = argparse.ArgumentParser(
        description="LLM RAG Evaluation CI/CD Quality Gate Runner"
    )
    parser.add_argument(
        "--api-url",
        type=str,
        default="http://localhost:8000",
        help="Base URL of FastAPI evaluation backend",
    )
    parser.add_argument(
        "--dataset-path",
        type=str,
        default="ci/test_dataset_ci.json",
        help="Path to JSON test dataset file",
    )
    parser.add_argument(
        "--min-faithfulness",
        type=float,
        default=0.85,
        help="Minimum required Faithfulness score threshold (0.0 - 1.0)",
    )
    parser.add_argument(
        "--min-relevance",
        type=float,
        default=0.80,
        help="Minimum required Answer Relevance score threshold (0.0 - 1.0)",
    )
    parser.add_argument(
        "--output-report",
        type=str,
        default="ci_eval_report.md",
        help="Path where Markdown report will be saved",
    )
    return parser.parse_args()


def run_ci_evaluation(args) -> int:
    """Execute evaluation workflow against API and return exit code 0 or 1."""
    api_url = args.api_url.rstrip("/")
    dataset_path = args.dataset_path

    print("\n" + "=" * 75)
    print(" 🚀 LLM EVALUATION CI/CD QUALITY GATE RUNNER ".center(75))
    print("=" * 75)

    if not os.path.exists(dataset_path):
        print(f"❌ Error: Dataset file '{dataset_path}' not found.")
        return 1

    with open(dataset_path, "r", encoding="utf-8") as f:
        dataset_items = json.load(f)

    print(f"📦 Loaded {len(dataset_items)} test triplets from '{dataset_path}'.")
    print(f"📡 API Endpoint: {api_url}/api/v1/evaluations/run")
    print(
        f"🎯 Quality Thresholds: Faithfulness >= {args.min_faithfulness:.2f} | Relevance >= {args.min_relevance:.2f}"
    )

    with httpx.Client(base_url=api_url, timeout=30.0) as client:
        # Step 1: Submit Evaluation Job
        try:
            res = client.post("/api/v1/evaluations/run", json={"items": dataset_items})
            if res.status_code != 202:
                print(f"❌ API returned HTTP {res.status_code}: {res.text}")
                return 1
            job_id = res.json()["job_id"]
            print(f"✅ Evaluation Job created (HTTP 202). Job ID: {job_id}")
        except Exception as exc:
            print(f"❌ Failed to communicate with API: {exc}")
            return 1

        # Step 2: Poll Job Status until COMPLETED or FAILED
        print("\n⏳ Polling job status...")
        start_time = time.time()

        while True:
            try:
                status_res = client.get(f"/api/v1/evaluations/status/{job_id}")
                if status_res.status_code != 200:
                    print(f"❌ Error polling job: HTTP {status_res.status_code}")
                    return 1
                job_data = status_res.json()
                status = job_data["status"]
                progress = job_data["progress"]
                cost = job_data["cost_usd"]

                print(
                    f"   [Polling] Status: {status:<10} | Progress: {progress}% | Cost: ${cost:.6f}"
                )

                if status in ["COMPLETED", "FAILED"]:
                    break
            except Exception as exc:
                print(f"❌ Polling error: {exc}")
                return 1
            time.sleep(2.0)

        total_latency = time.time() - start_time

        # Step 3: Handle Job Failure or Completion
        if status == "FAILED":
            err_msg = job_data.get("error_message", "Unknown error")
            print(f"\n❌ Job failed on backend with error: {err_msg}")
            # Write failure report
            failure_report = f"## 🔴 RAG Quality Gate Status: **FAILED**\n\nBackend error: `{err_msg}`\n"
            with open(args.output_report, "w", encoding="utf-8") as f:
                f.write(failure_report)
            return 1

        results = job_data.get("result", [])
        if not results:
            print("❌ No evaluation results returned from job.")
            return 1

        # Step 4: Calculate Averages & Validate Quality Gate
        faith_scores = [
            r.get("metrics", {}).get("faithfulness", {}).get("score", 0.0)
            for r in results
        ]
        rel_scores = [
            r.get("metrics", {}).get("answer_relevance", {}).get("score", 0.0)
            for r in results
        ]

        avg_faith = sum(faith_scores) / len(faith_scores) if faith_scores else 0.0
        avg_rel = sum(rel_scores) / len(rel_scores) if rel_scores else 0.0

        passed = (avg_faith >= args.min_faithfulness) and (avg_rel >= args.min_relevance)

        # Step 5: Format and Save Markdown Report
        markdown_report = format_markdown_report(
            results=results,
            min_faithfulness=args.min_faithfulness,
            min_relevance=args.min_relevance,
            total_cost_usd=job_data.get("cost_usd", 0.0),
            total_latency_seconds=total_latency,
        )

        with open(args.output_report, "w", encoding="utf-8") as f:
            f.write(markdown_report)

        print(f"\n📝 Markdown report written to '{args.output_report}'.")

        print("\n" + "=" * 75)
        if passed:
            print(f" ✅ QUALITY GATE PASSED: Faithfulness={avg_faith:.4f}, Relevance={avg_rel:.4f} ".center(75))
            print("=" * 75 + "\n")
            return 0
        else:
            print(f" ❌ QUALITY GATE FAILED: Faithfulness={avg_faith:.4f}, Relevance={avg_rel:.4f} ".center(75))
            print("=" * 75 + "\n")
            return 1


if __name__ == "__main__":
    cli_args = parse_args()
    sys.exit(run_ci_evaluation(cli_args))
