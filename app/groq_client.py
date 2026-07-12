"""Groq integration: rewrite a README via the OpenAI-compatible endpoint."""

from __future__ import annotations

import os
import re

import httpx

from app.prompt import (
    DEFAULT_LENGTH,
    DEFAULT_MEANNESS,
    build_system_prompt,
)

_GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
_DEFAULT_MODEL = "llama-3.3-70b-versatile"

# Output ceiling per length level (a ceiling, not a target — the prompt drives
# the actual length).
_MAX_TOKENS = {"short": 600, "medium": 1400, "long": 2600}

# Char budget for the input README (~4 chars/token). Groq free tier caps us at
# 12k tokens/MINUTE, so we deliberately keep the input small: a roast only needs
# the top of the readme (title, intro, install, usage), and a big README sent
# whole would eat the entire per-minute budget on its own. ~16k chars ≈ 4k
# tokens, leaving room for the system prompt + a "long" completion within 12k.
MAX_INPUT_CHARS = 16_000


class GroqError(Exception):
    """Base class for Groq errors, carrying an HTTP-ish status for main.py."""

    status = 502

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class GroqNotConfigured(GroqError):
    status = 500


class GroqRateLimited(GroqError):
    status = 429

    def __init__(self, message: str, retry_after: str | None = None):
        super().__init__(message)
        self.retry_after = retry_after


def _clean(markdown: str) -> str:
    """Strip low-signal noise before sending to the model.

    Removes the stuff the roast would discard anyway (badges, images, HTML
    comments) so the limited input budget carries actual content — title,
    prose, install/usage — instead of shields.io walls and TOC decoration.
    """
    md = markdown

    # HTML comments (<!-- ... -->), often big license/TOC blocks.
    md = re.sub(r"<!--.*?-->", "", md, flags=re.DOTALL)

    # Markdown images ![alt](url) — badges, logos, screenshots.
    md = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md)
    # Links whose text just became empty after image removal: [](url).
    md = re.sub(r"\[\s*\]\([^)]*\)", "", md)

    # Raw <img>/<picture>/<source> tags (screenshots in HTML form).
    md = re.sub(r"</?(?:img|picture|source)\b[^>]*>", "", md, flags=re.IGNORECASE)

    # Collapse the blank lines all that removal leaves behind.
    md = re.sub(r"[ \t]+\n", "\n", md)
    md = re.sub(r"\n{3,}", "\n\n", md)

    return md.strip()


def _prepare_input(markdown: str) -> str:
    """Clean, then trim to the input budget (head), noting any truncation."""
    md = _clean(markdown)
    if len(md) <= MAX_INPUT_CHARS:
        return md
    return md[:MAX_INPUT_CHARS] + "\n\n[...README truncated, was too long...]"


def rewrite_readme(markdown: str,
                   meanness: str = DEFAULT_MEANNESS,
                   length: str = DEFAULT_LENGTH) -> str:
    """Send the README to Groq and return the roasted markdown.

    meanness: "low" | "medium" | "high"; length: "short" | "medium" | "long".
    Raises GroqNotConfigured (no key), GroqRateLimited (429), or GroqError.
    """
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise GroqNotConfigured("GROQ_API_KEY is not set on the server.")

    model = os.getenv("GROQ_MODEL") or _DEFAULT_MODEL

    payload = {
        "model": model,
        "temperature": 1.05,
        # Nudge it away from repeating the same stock asides over and over.
        "frequency_penalty": 0.7,
        "presence_penalty": 0.5,
        # Ceiling scales with the requested length level.
        "max_tokens": _MAX_TOKENS.get(length, _MAX_TOKENS[DEFAULT_LENGTH]),
        "messages": [
            {"role": "system",
             "content": build_system_prompt(meanness, length)},
            {"role": "user", "content": _prepare_input(markdown)},
        ],
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        resp = httpx.post(_GROQ_URL, json=payload, headers=headers, timeout=90.0)
    except httpx.HTTPError as exc:
        raise GroqError(f"Couldn't reach Groq: {exc}") from exc

    if resp.status_code == 429:
        retry_after = resp.headers.get("retry-after")
        hint = f" Try again in {retry_after}s." if retry_after else ""
        raise GroqRateLimited(
            "Groq is rate limiting us right now." + hint,
            retry_after=retry_after,
        )
    if resp.status_code == 401:
        raise GroqError("Groq rejected the API key (401).")
    if resp.status_code != 200:
        # Surface Groq's error message when available.
        detail = ""
        try:
            detail = resp.json().get("error", {}).get("message", "")
        except Exception:
            detail = resp.text[:200]
        raise GroqError(f"Groq returned {resp.status_code}. {detail}".strip())

    try:
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, ValueError) as exc:
        raise GroqError(f"Unexpected response shape from Groq: {exc}") from exc

    if not content or not content.strip():
        raise GroqError("Groq returned an empty rewrite.")

    return content.strip()
