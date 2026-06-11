#!/usr/bin/env python3
"""
Burning Man Camp Research Agent CLI

USAGE:
  python main.py [--send-emails] [--max-camps N] [--skip-scrape] [--no-analyze]
"""

import argparse
import json
import sys
from pathlib import Path
from dataclasses import asdict


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--send-emails", action="store_true")
    parser.add_argument("--max-camps", type=int, default=None)
    parser.add_argument("--skip-scrape", action="store_true")
    parser.add_argument("--no-analyze", action="store_true")
    args = parser.parse_args()

    import config

    if args.skip_scrape and Path(config.CACHE_FILE).exists():
        print(f"[main] Loading cached camps from {config.CACHE_FILE} ...")
        from scraper import Camp
        camps = [Camp(**c) for c in json.loads(Path(config.CACHE_FILE).read_text())]
    else:
        print(f"[main] Scraping: {config.CAMPS_URL}")
        if args.max_camps:
            config.MAX_CAMPS = args.max_camps
        from scraper import run_scraper
        camps = run_scraper()
        print(f"[main] Scraped {len(camps)} camps.")
        Path(config.CACHE_FILE).write_text(json.dumps([asdict(c) for c in camps], indent=2))

    if not camps:
        print("[main] No camps found.")
        sys.exit(1)

    if not args.no_analyze:
        print(f"[main] Analyzing {len(camps)} camps with Claude AI ...")
        from analyzer import analyze_all_camps
        camps = analyze_all_camps(camps)

    from emailer import send_emails
    emails_log = send_emails(camps, dry_run=not args.send_emails)

    from excel_writer import write_excel
    excel_path = write_excel(camps, emails_log)

    top = [c for c in camps if c.budget_fit in ("yes", "unknown") and c.amenity_score >= 8]
    print(f"\nBurning Man {config.BURN_YEAR} — Complete")
    print(f"  Camps scraped: {len(camps)}")
    print(f"  Top picks:     {len(top)}")
    print(f"  Emails:        {len(emails_log)}")
    print(f"  Excel:         {excel_path}")
    if top:
        print("\nTop 10:")
        for i, c in enumerate(top[:10], 1):
            print(f"  {i}. [{c.amenity_score}/12] {c.name}")


if __name__ == "__main__":
    main()
