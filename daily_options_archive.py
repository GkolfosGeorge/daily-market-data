"""
daily_options_archive.py

Headless entry point for automated (GitHub Actions) daily runs. Downloads
today's options chain for the configured universe and archives it to
options_archive/ as Parquet — no notebook required.
"""

import os

import pandas as pd

from ticker_provider import get_tickers
from options_scanner import OptionsScanner

UNIVERSE = "sp500"
CACHE_FOLDER = "cache"
ARCHIVE_FOLDER = "options_archive"
MIN_DAYS_TO_EXPIRY = 7
MAX_DAYS_TO_EXPIRY = 60
MIN_QUOTED_SHARE = 0.5   # normal runs ~0.70-0.80, night/pre-market runs < 0.10


def quoted_share(chain: pd.DataFrame) -> float:
    return float(((chain["bid"] > 0) & (chain["ask"] > 0)).mean())


def main():
    tickers = get_tickers(UNIVERSE, folder_path=CACHE_FOLDER)
    print(f"Universe: {UNIVERSE} -> {len(tickers)} tickers")

    scanner = OptionsScanner(min_days=MIN_DAYS_TO_EXPIRY, max_days=MAX_DAYS_TO_EXPIRY)
    scanner.scan(tickers)

    saved_path = scanner.save_full_chain_archive(
        snapshot_date=os.environ.get("SNAPSHOT_DATE") or None, folder_path=ARCHIVE_FOLDER)
    if saved_path is None:
        raise RuntimeError("Archive save failed or produced no data.")

    print(f"Saved: {saved_path}")

    share = quoted_share(pd.read_parquet(saved_path, columns=["bid", "ask"]))
    print(f"Contracts with bid and ask: {share:.0%}")
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a", encoding="utf-8") as out:
        out.write(f"quotes_ok={'true' if share >= MIN_QUOTED_SHARE else 'false'}\n")


if __name__ == "__main__":
    main()
