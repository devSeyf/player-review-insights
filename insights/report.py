"""Render insights as a Markdown report."""

from collections import Counter
from datetime import date

from .analyzer import Insights, Severity
from .scraper import Review

SEVERITY_ICON = {Severity.high: "🔴", Severity.medium: "🟠", Severity.low: "🟢"}


def _rating_bar(reviews: list[Review]) -> str:
    counts = Counter(r.rating for r in reviews)
    total = len(reviews) or 1
    rows = []
    for stars in range(5, 0, -1):
        n = counts.get(stars, 0)
        bar = "█" * round(20 * n / total)
        rows.append(f"| {'★' * stars} | {bar} {n} |")
    return "| Rating | Reviews |\n|---|---|\n" + "\n".join(rows)


def render_report(game_name: str, reviews: list[Review], insights: Insights, days: int) -> str:
    avg = sum(r.rating for r in reviews) / len(reviews)
    by_id = {r.id: r for r in reviews}

    out = [
        f"# Player Review Insights – {game_name}",
        "",
        f"_Generated {date.today():%Y-%m-%d} · last {days} days · "
        f"{len(reviews)} Google Play reviews · average rating {avg:.2f}/5_",
        "",
        f"**Overall:** {insights.overall_sentiment}",
        "",
        "## Rating distribution",
        "",
        _rating_bar(reviews),
        "",
        "## Top issues",
        "",
        "| # | Issue | Category | Severity | Reviews | Avg rating |",
        "|---|---|---|---|---|---|",
    ]

    for i, issue in enumerate(insights.top_issues, 1):
        # Count only review IDs that really exist in the data, instead of trusting the model's number.
        linked = {rid for rid in issue.review_ids if rid in by_id}
        ratings = [by_id[rid].rating for rid in linked]
        issue_avg = f"{sum(ratings) / len(ratings):.1f}" if ratings else "–"
        out.append(
            f"| {i} | {issue.title} | {issue.category.value} | "
            f"{SEVERITY_ICON[issue.severity]} {issue.severity.value} | {len(linked)} | {issue_avg} |"
        )

    out += ["", "## Details", ""]
    for i, issue in enumerate(insights.top_issues, 1):
        out += [f"### {i}. {issue.title}", "", issue.summary, ""]
        out += [f"> “{q}”" for q in issue.quotes]
        out.append("")

    out += ["## What players love", ""]
    out += [f"- {item}" for item in insights.what_players_love]
    out += ["", "## Recommended actions", ""]
    out += [f"{i}. {a}" for i, a in enumerate(insights.recommended_actions, 1)]
    out.append("")

    return "\n".join(out)
