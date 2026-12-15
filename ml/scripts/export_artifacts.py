"""Export the catalogue, tagged bank, manifest and browser model."""

import argparse
import sys
from pathlib import Path


def main() -> None:
    # Use the shared source without installing the training project's dependencies.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from mapa_errores.browser_export import export_artifacts

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Sentence Transformers checkpoint or Hub ID")
    parser.add_argument("--catalog", required=True, type=Path)
    parser.add_argument("--bank", required=True, type=Path)
    parser.add_argument("--labels", type=Path, help="Gold label rows from the labelling tool")
    parser.add_argument("--variant", required=True, choices=("eedi", "libre"))
    parser.add_argument(
        "--threshold", default=0.32, type=float,
        help="Minimum cosine score for a diagnosis (default: %(default)s)",
    )
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument(
        "--include-fp32", action="store_true", help="Keep the full-precision ONNX graph for a local benchmark",
    )
    args = parser.parse_args()
    export_artifacts(
        args.model, args.catalog, args.bank, args.labels, args.variant, args.threshold, args.out,
        include_fp32=args.include_fp32,
    )
    print(f"Exported artifacts to {args.out}")


if __name__ == "__main__":
    main()
