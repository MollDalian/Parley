"""Run the RAG evaluation against the real Ollama embedding model.

Usage (from backend/):
    .venv\\Scripts\\python.exe scripts\\eval_rag.py
    .venv\\Scripts\\python.exe scripts\\eval_rag.py --k 4 --set eval\\rag_set.json
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.embeddings import embed
from app.eval_rag import evaluate, load_set


async def main(k: int, path: Path) -> int:
    documents, questions = load_set(path)
    report = await evaluate(documents, questions, embed, k=k)

    for result in report.results:
        status = f"rank {result.rank}" if result.found else "not found"
        print(f"  {status:>14}  {result.question}")

    print(
        f"\nrecall@{k}: {report.recall:.0%}   "
        f"MRR: {report.mrr:.2f}   ({len(report.results)} questions)"
    )
    return 0 if report.recall >= 0.8 else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RAG evaluation")
    parser.add_argument("--k", type=int, default=4)
    parser.add_argument(
        "--set",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "eval" / "rag_set.json",
    )
    arguments = parser.parse_args()
    raise SystemExit(asyncio.run(main(arguments.k, arguments.set)))
