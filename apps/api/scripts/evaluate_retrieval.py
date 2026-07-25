#!/usr/bin/env python3
"""Run the Phase 4 retrieval governance golden set against the live chat stack."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

# Allow running as `python scripts/evaluate_retrieval.py` from apps/api.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.chat.service import answer_question
from app.db.session import async_session_factory
from app.evaluation.retrieval import (
    evaluate_chat_response,
    failed_eval_result,
    load_retrieval_eval_cases,
    summarize_eval_results,
)
from app.schemas.chat import ChatRequest

DEFAULT_CASES_PATH = Path(__file__).resolve().parents[1] / "evals" / "retrieval_golden.json"


async def run_eval(cases_path: Path) -> dict:
    cases = load_retrieval_eval_cases(cases_path)
    results = []

    async with async_session_factory() as session:
        for case in cases:
            request = ChatRequest(
                question=case.question,
                persona=case.persona,
                allowed_issuers=case.allowed_issuers,
            )
            try:
                response = await answer_question(session=session, request=request)
                results.append(evaluate_chat_response(case=case, response=response))
            except Exception as exc:  # noqa: BLE001
                results.append(failed_eval_result(case, exc))

    return summarize_eval_results(results)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Phase 4 retrieval golden-set eval")
    parser.add_argument(
        "--cases",
        type=Path,
        default=DEFAULT_CASES_PATH,
        help="Path to retrieval eval cases JSON",
    )
    args = parser.parse_args()

    summary = asyncio.run(run_eval(args.cases))
    print(json.dumps(summary, indent=2, sort_keys=True))
    raise SystemExit(0 if summary["passed"] else 1)


if __name__ == "__main__":
    main()
