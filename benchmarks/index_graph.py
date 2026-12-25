"""Reproducible local cold/warm SQLite graph indexing benchmark."""

from __future__ import annotations

import argparse
import tempfile
import time
from pathlib import Path

from agentforge.graph_index import index_graph


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--files", type=int, default=1000)
    args = parser.parse_args()
    if not 1 <= args.files <= 1000:
        parser.error("--files must be between 1 and 1000 (AgentForge graph safety limit).")
    with tempfile.TemporaryDirectory(prefix="agentforge-bench-") as temp:
        root = Path(temp)
        for number in range(args.files):
            (root / f"module_{number:05}.py").write_text(
                f"def symbol_{number}(value):\n    return value + {number}\n", encoding="utf-8"
            )
        started = time.perf_counter()
        cold = index_graph(root)
        cold_seconds = time.perf_counter() - started
        started = time.perf_counter()
        warm = index_graph(root)
        warm_seconds = time.perf_counter() - started
    print(f"files={args.files} cold_seconds={cold_seconds:.3f} warm_seconds={warm_seconds:.3f}")
    print(
        f"cold_indexed={cold['indexed']} warm_reused={warm['reused']} python={__import__('sys').version.split()[0]} platform={__import__('platform').platform()}"
    )


if __name__ == "__main__":
    main()
