"""Fetch recent Google Play reviews for a game."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from google_play_scraper import Sort, reviews


@dataclass
class Review:
    id: str
    rating: int
    text: str
    date: datetime
    app_version: str | None
    thumbs_up: int


def fetch_reviews(
    app_id: str,
    days: int = 7,
    max_reviews: int = 500,
    lang: str = "en",
    country: str = "us",
) -> list[Review]:
    """Return the newest reviews from the last `days` days (up to `max_reviews`).

    Google Play returns reviews in pages, newest first, so we keep paging
    until we pass the date cutoff or hit the limit.
    """
    cutoff = datetime.now() - timedelta(days=days)
    collected: list[Review] = []
    token = None

    while len(collected) < max_reviews:
        batch, token = reviews(
            app_id,
            lang=lang,
            country=country,
            sort=Sort.NEWEST,
            count=min(200, max_reviews - len(collected)),
            continuation_token=token,
        )
        if not batch:
            break

        for r in batch:
            if r["at"] < cutoff:
                return collected[:max_reviews]
            text = (r.get("content") or "").strip()
            if not text:
                continue
            collected.append(
                Review(
                    id=r["reviewId"],
                    rating=r["score"],
                    text=text,
                    date=r["at"],
                    app_version=r.get("reviewCreatedVersion"),
                    thumbs_up=r.get("thumbsUpCount", 0),
                )
            )

        if token is None:
            break

    # Google Play can return slightly more than requested; enforce the limit.
    return collected[:max_reviews]
