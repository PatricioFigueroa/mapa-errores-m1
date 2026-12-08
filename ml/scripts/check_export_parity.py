"""Compare CPU PyTorch and quantized ONNX retrieval over 20 queries."""

import argparse
import sys
from pathlib import Path


def main() -> int:
    # Use the shared source without installing the training project's dependencies.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from mapa_errores.browser_export import PARITY_MIN_MATCHES, check_parity

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Original Sentence Transformers checkpoint or Hub ID")
    parser.add_argument("--artifacts", required=True, type=Path)
    parser.add_argument("--bank", type=Path, help="Query bank (defaults to public contract fixtures)")
    args = parser.parse_args()
    result = check_parity(args.model, args.artifacts, args.bank)
    print(f"Same top-5 IDs: {result.same_top_five}/{result.total} (minimum {PARITY_MIN_MATCHES})")
    print(f"Same top-5 order: {result.same_order}/{result.total}")
    print(f"Same top-1 ID: {result.same_top_one}/{result.total}")
    return int(result.same_top_five < PARITY_MIN_MATCHES)


if __name__ == "__main__":
    raise SystemExit(main())
