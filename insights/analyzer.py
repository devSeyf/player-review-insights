"""Turn raw player reviews into structured insights with an LLM.

Every provider gets the same prompt and the same Pydantic schema, and must
return a validated `Insights` object. Adding a provider means writing one
small class with an `analyze()` method (Strategy pattern).
"""

from enum import Enum
from typing import Protocol

from pydantic import BaseModel, Field

from .config import DEFAULT_MODELS
from .scraper import Review


# ---------- Output schema ----------

class Category(str, Enum):
    bug = "bug"
    performance = "performance"
    balance = "balance"
    matchmaking = "matchmaking"
    cheating = "cheating"
    monetization = "monetization"
    ads = "ads"
    controls_ux = "controls_ux"
    content_request = "content_request"
    praise = "praise"
    other = "other"


class Severity(str, Enum):
    high = "high"
    medium = "medium"
    low = "low"


class Issue(BaseModel):
    title: str = Field(description="Short, specific name, e.g. 'Game freezes after match ends'")
    category: Category
    severity: Severity = Field(description="Impact on retention or revenue")
    mentions: int = Field(description="How many of the given reviews mention this")
    summary: str = Field(description="1-2 sentences describing what players report")
    quotes: list[str] = Field(description="1-3 short verbatim quotes from the reviews")
    review_ids: list[str] = Field(description="IDs of the reviews that mention this")


class Insights(BaseModel):
    overall_sentiment: str = Field(description="One sentence on the general mood")
    top_issues: list[Issue] = Field(description="Problems and requests, most important first")
    what_players_love: list[str] = Field(description="Things players praise, short bullets")
    recommended_actions: list[str] = Field(description="3-5 concrete next steps for the team")


# ---------- Prompt ----------

SYSTEM_PROMPT = """You analyze Google Play reviews of a mobile FPS game for its development team.

Group reviews into concrete, actionable issues. Prefer specific issues ("crash when \
opening the shop on Android 14") over vague ones ("bugs"). Rank issues by how many \
players mention them and how much they hurt retention or revenue.

Rules:
- Count mentions honestly; only cite review IDs that really mention the issue.
- Quotes must be copied verbatim from the reviews (you may shorten with "...").
- Reviews may be in any language; write your analysis in English.
- Ignore spam and reviews with no real content ("good", "nice")."""


def build_user_prompt(game_name: str, reviews: list[Review]) -> str:
    lines = []
    for r in reviews:
        version = r.app_version or "unknown"
        lines.append(
            f"[id={r.id} | rating={r.rating}/5 | version={version} | "
            f"helpful={r.thumbs_up} | date={r.date:%Y-%m-%d}]\n{r.text}"
        )
    body = "\n\n".join(lines)
    return f"Game: {game_name}\nNumber of reviews: {len(reviews)}\n\n<reviews>\n{body}\n</reviews>"


class AnalysisError(RuntimeError):
    """Raised when a provider can't produce valid insights (bad key, refusal, network...)."""


# ---------- Providers ----------

class Provider(Protocol):
    def analyze(self, game_name: str, reviews: list[Review]) -> Insights: ...


class GeminiProvider:
    """Google Gemini via the google-genai SDK. Needs GEMINI_API_KEY (free from Google AI Studio)."""

    def __init__(self, model: str):
        from google import genai

        try:
            self.client = genai.Client()
        except ValueError as e:  # raised when no API key is set
            raise AnalysisError("No Gemini API key. Set GEMINI_API_KEY (get one free at aistudio.google.com).") from e
        self.model = model

    def analyze(self, game_name: str, reviews: list[Review]) -> Insights:
        from google.genai import errors, types

        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=build_user_prompt(game_name, reviews),
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    response_schema=Insights,
                ),
            )
        except errors.APIError as e:
            raise AnalysisError(f"Gemini API error ({e.code}): {e.message}") from e

        if isinstance(response.parsed, Insights):
            return response.parsed
        if not response.text:
            raise AnalysisError("Gemini returned an empty response (possibly blocked by safety filters).")
        return Insights.model_validate_json(response.text)


class ClaudeProvider:
    """Anthropic Claude. Needs `ant auth login` or ANTHROPIC_API_KEY."""

    def __init__(self, model: str):
        import anthropic

        self.anthropic = anthropic
        self.client = anthropic.Anthropic()
        self.model = model

    def analyze(self, game_name: str, reviews: list[Review]) -> Insights:
        anthropic = self.anthropic
        try:
            response = self.client.beta.messages.parse(
                model=self.model,
                max_tokens=16000,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                output_config={"effort": "medium"},
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": build_user_prompt(game_name, reviews)}],
                output_format=Insights,
            )
        except anthropic.AuthenticationError as e:
            raise AnalysisError("Invalid Anthropic credentials. Run `ant auth login` or set ANTHROPIC_API_KEY.") from e
        except anthropic.APIStatusError as e:
            raise AnalysisError(f"Anthropic API error ({e.status_code}): {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise AnalysisError("Network error while calling Anthropic.") from e
        except TypeError as e:
            # The SDK raises this before sending when no credentials are configured at all.
            if "authentication" not in str(e):
                raise
            raise AnalysisError("No Anthropic credentials. Run `ant auth login` or set ANTHROPIC_API_KEY.") from e

        if response.stop_reason == "refusal":
            raise AnalysisError(f"Claude declined to analyze the reviews: {response.stop_details}")
        if response.stop_reason == "max_tokens":
            raise AnalysisError("Response was cut off (max_tokens). Try fewer reviews.")
        return response.parsed_output


class OllamaProvider:
    """A local model through Ollama (https://ollama.com). Free, no API key, runs on your machine."""

    def __init__(self, model: str):
        import ollama

        self.ollama = ollama
        self.model = model

    def analyze(self, game_name: str, reviews: list[Review]) -> Insights:
        try:
            response = self.ollama.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": build_user_prompt(game_name, reviews)},
                ],
                format=Insights.model_json_schema(),
                options={"num_ctx": 32768},
            )
        except self.ollama.ResponseError as e:
            raise AnalysisError(f"Ollama error: {e.error} (did you run `ollama pull {self.model}`?)") from e
        except ConnectionError as e:
            raise AnalysisError("Can't reach Ollama. Is it installed and running?") from e
        return Insights.model_validate_json(response.message.content)


PROVIDERS = {"gemini": GeminiProvider, "claude": ClaudeProvider, "ollama": OllamaProvider}


def get_provider(name: str, model: str | None = None) -> Provider:
    return PROVIDERS[name](model or DEFAULT_MODELS[name])
