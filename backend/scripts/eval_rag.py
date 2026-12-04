"""Draait de RAG-evaluatie tegen de echte embedding-model van Ollama.

Gebruik (vanuit backend/):
    .venv\\Scripts\\python.exe scripts\\eval_rag.py
    .venv\\Scripts\\python.exe scripts\\eval_rag.py --k 4 --set eval\\rag_set.json
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.embeddings import embed  # noqa: E402
from app.eval_rag import evalueer, load_set  # noqa: E402


async def main(k: int, pad: Path) -> int:
    documents, questions = load_set(pad)
    rapport = await evalueer(documents, questions, embed, k=k)

    for treffer in rapport.treffers:
        status = f"rang {treffer.rang}" if treffer.geraakt else "niet gevonden"
        print(f"  {status:>14}  {treffer.question}")

    print(
        f"\nrecall@{k}: {rapport.recall:.0%}   "
        f"MRR: {rapport.mrr:.2f}   ({len(rapport.treffers)} vragen)"
    )
    return 0 if rapport.recall >= 0.8 else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RAG-evaluatie")
    parser.add_argument("--k", type=int, default=4)
    parser.add_argument(
        "--set",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "eval" / "rag_set.json",
    )
    argumenten = parser.parse_args()
    raise SystemExit(asyncio.run(main(argumenten.k, argumenten.set)))
