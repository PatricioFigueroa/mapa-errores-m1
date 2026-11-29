"""Download licensed Eedi competition files to the ignored local data directory."""

import os
from pathlib import Path


def main() -> None:
    kaggle_dir = Path.home() / ".kaggle"
    has_token = os.environ.get("KAGGLE_API_TOKEN") or (kaggle_dir / "access_token").is_file()
    has_legacy = (os.environ.get("KAGGLE_USERNAME") and os.environ.get("KAGGLE_KEY")) or (kaggle_dir / "kaggle.json").is_file()
    if not (has_token or has_legacy):
        raise SystemExit(
            "Kaggle credentials missing: save the API token from https://www.kaggle.com/settings/api "
            "to ~/.kaggle/access_token (or set KAGGLE_API_TOKEN), or provide a legacy ~/.kaggle/kaggle.json"
        )
    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()
    target = Path(__file__).resolve().parents[2] / "data" / "eedi"
    target.mkdir(parents=True, exist_ok=True)
    api.competition_download_files("eedi-mining-misconceptions-in-mathematics", path=str(target), quiet=False)


if __name__ == "__main__":
    main()
