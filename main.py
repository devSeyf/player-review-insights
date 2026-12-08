"""Player Review Insights – turn Google Play reviews into an actionable report.

Usage:
    python main.py                                   # all games, last 30 days, Gemini (free)
    python main.py --game critical-strike --days 7
    python main.py --provider claude                 # or: ollama
"""

import argparse
import sys
from datetime import date
from pathlib import Path

from insights.analyzer import PROVIDERS, AnalysisError, get_provider
from insights.config import GAMES
from insights.report import render_report
from insights.scraper import fetch_reviews


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game", choices=[*GAMES, "all"], default="all")
    parser.add_argument("--days", type=int, default=30, help="How far back to look (default 30)")
    parser.add_argument("--max-reviews", type=int, default=500)
    parser.add_argument("--lang", default="en", help="Review language, e.g. en, tr, ar")
    parser.add_argument("--country", default="us")
    parser.add_argument("--provider", choices=list(PROVIDERS), default="gemini")
    parser.add_argument("--model", help="Override the provider's default model")
    parser.add_argument("--out", default="reports", help="Output folder")
    args = parser.parse_args()

    try:
        provider = get_provider(args.provider, args.model)
    except AnalysisError as e:
        print(f"✗ {e}")
        return 1

    games = GAMES if args.game == "all" else {args.game: GAMES[args.game]}
    out_dir = Path(args.out)
    out_dir.mkdir(exist_ok=True)

    for slug, game in games.items():
        print(f"→ {game['name']}: fetching reviews...")
        reviews = fetch_reviews(game["app_id"], args.days, args.max_reviews, args.lang, args.country)
        if not reviews:
            print("  no reviews found, skipping")
            continue
        print(f"  {len(reviews)} reviews, analyzing with {args.provider}...")

        try:
            insights = provider.analyze(game["name"], reviews)
        except AnalysisError as e:
            print(f"  ✗ {e}")
            return 1

        path = out_dir / f"{slug}-{date.today():%Y-%m-%d}.md"
        path.write_text(render_report(game["name"], reviews, insights, args.days), encoding="utf-8")
        print(f"  ✓ report saved: {path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
