# 🎮 Player Review Insights

An AI tool that reads what players say about a game on Google Play and turns it into a short, actionable report for the dev team: top issues ranked by impact, real player quotes, what players love, and recommended next steps.

Built for **Critical Strike** and **Polygun Arena**, but any Google Play game can be added in one line.

## Why

Mobile games get hundreds of reviews every week. Reading them by hand is slow, and the important signals (a crash after the latest update, an unfair weapon, an annoying ad) get lost among "good game" reviews. This tool does the reading and leaves the team with a report they can act on.

## How it works

```
Google Play reviews ──► scraper.py ──► analyzer.py (Gemini / Claude / Ollama) ──► report.py ──► reports/*.md
```

1. **Fetch**: `insights/scraper.py` pulls the newest reviews (rating, text, app version, helpful votes) for the chosen time window.
2. **Analyze**: `insights/analyzer.py` sends them to an LLM with a focused prompt and gets back **structured output** validated by a Pydantic schema: issues with category, severity, mention count, verbatim quotes and the IDs of the reviews behind each issue. The LLM is pluggable: **Gemini** (default, free tier), **Claude**, or a **local model via Ollama**.
3. **Report**: `insights/report.py` renders a Markdown report. Numbers that can be computed in code (rating distribution, average rating per issue) are calculated from the raw data, not left to the model.

## Quick start

```bash
pip install -r requirements.txt

# Free Gemini API key from https://aistudio.google.com
export GEMINI_API_KEY=...          # PowerShell: $env:GEMINI_API_KEY="..."

python main.py                                  # both games, last 30 days
python main.py --game critical-strike --days 7  # one game, last week
python main.py --lang tr --country tr           # Turkish reviews
```

### Other providers

| Provider | Flag | Setup |
|---|---|---|
| Gemini (default) | `--provider gemini` | `GEMINI_API_KEY` from Google AI Studio (free tier) |
| Claude | `--provider claude` | `ant auth login` or `ANTHROPIC_API_KEY` |
| Ollama (local) | `--provider ollama` | Install [Ollama](https://ollama.com), then `ollama pull qwen3:8b` |

Use `--model` to pick a different model for any provider.

Reports are saved to `reports/<game>-<date>.md`.

## Adding a game

Add an entry to `GAMES` in `insights/config.py`:

```python
"my-game": {"name": "My Game", "app_id": "com.example.mygame"},
```

## Example report

See [`reports/`](reports/) for sample output.

## Design notes

- **Pluggable LLM (Strategy pattern).** Every provider gets the same prompt and schema and must return the same validated `Insights` object, so switching models is one flag and adding a provider is one small class.
- **One request per game.** A month of reviews fits easily in the model's context, so there is no chunking or map-reduce step to get wrong.
- **Structured output instead of free text.** The report layout never breaks, and every issue links back to real review IDs, so claims can be checked.
- **Verify, don't trust.** Quotes must be verbatim, and counts like average rating per issue are recomputed from the source reviews.

## Ideas for next steps

- Compare two app versions to catch regressions right after a release
- Schedule a weekly run and post the summary to Slack/Discord
- Expose the analysis as an MCP server so the team can ask questions like "what are players saying about the new map?"

## Tech

Python 3.10+ · Google Gen AI SDK (Gemini) · Anthropic Python SDK (Claude) · Ollama · google-play-scraper · Pydantic
