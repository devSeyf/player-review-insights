"""Games we track and shared settings."""

GAMES = {
    "critical-strike": {
        "name": "Critical Strike CS: Online FPS",
        "app_id": "com.critical.strike2",
    },
    "polygun-arena": {
        "name": "Polygun Arena: Online Shooter",
        "app_id": "com.polygon.arena",
    },
}

# Default model per provider (override with --model)
DEFAULT_MODELS = {
    "gemini": "gemini-3.6-flash",   # free tier via Google AI Studio
    "claude": "claude-opus-5-5",
    "ollama": "qwen3:8b",           # runs locally, no API key
}
