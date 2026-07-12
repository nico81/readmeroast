"""FastAPI app: POST /rewrite, GET /health, plus static frontend serving.

In production a reverse proxy mounts this under /api/ and strips that prefix,
so internally the app sees /rewrite and /health. Running standalone (uvicorn)
they live at the root too, which is handy for local testing.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env before anything reads os.getenv (github token, groq key/model).
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import github, groq_client
from app.cache import TTLCache
from app.ratelimit import IPRateLimiter

app = FastAPI(title="README Roast")

_PUBLIC_DIR = Path(__file__).resolve().parent.parent / "public"

# Roast results, keyed by (repo, meanness, length). 24h TTL, bounded size.
_cache = TTLCache(max_entries=256, ttl_seconds=24 * 3600)

# Per-IP rate limit: caps one client from burning the Groq budget.
# 10 roasts/minute and 60/hour — generous for a human, tight for a bot.
_limiter = IPRateLimiter([(10, 60), (60, 3600)])


def _client_ip(request: Request) -> str:
    """Real client IP, accounting for Cloudflare + nginx in front."""
    cf = request.headers.get("cf-connecting-ip")
    if cf:
        return cf.strip()
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    xr = request.headers.get("x-real-ip")
    if xr:
        return xr.strip()
    return request.client.host if request.client else "unknown"

# The API lives on a router included twice: at the root (what the reverse proxy
# hits after stripping the /api/ prefix) and under /api (so the browser can hit
# the same relative path — api/rewrite — when the app is served standalone).
router = APIRouter()


_MEANNESS_LEVELS = {"low", "medium", "high"}
_LENGTH_LEVELS = {"short", "medium", "long"}


class RewriteRequest(BaseModel):
    url: str
    meanness: str = "medium"
    length: str = "medium"


@router.get("/health")
def health():
    return {"ok": True}


@router.post("/rewrite")
def rewrite(req: RewriteRequest, request: Request):
    # 0) Per-IP rate limit.
    allowed, retry_after = _limiter.check(_client_ip(request))
    if not allowed:
        return JSONResponse(
            status_code=429,
            content={"error": "whoa, slow down — too many roasts from your ip. give it a minute."},
            headers={"Retry-After": str(retry_after)},
        )

    # Normalize knob values (unknown -> medium).
    meanness = req.meanness if req.meanness in _MEANNESS_LEVELS else "medium"
    length = req.length if req.length in _LENGTH_LEVELS else "medium"

    # 1) Parse the URL (cheap, no network) so we can key the cache by repo.
    try:
        owner, name = github.parse_repo(req.url)
    except github.GitHubError as exc:
        return JSONResponse(status_code=exc.status, content={"error": exc.message})
    repo = f"{owner}/{name}"

    # 2) Cache hit? Same repo + same knobs -> skip GitHub and Groq entirely.
    cache_key = (repo, meanness, length)
    cached = _cache.get(cache_key)
    if cached is not None:
        return cached

    # 3) Fetch README from GitHub.
    try:
        original = github.fetch_readme(owner, name)
    except github.GitHubError as exc:
        return JSONResponse(status_code=exc.status, content={"error": exc.message})

    # 4) Rewrite via Groq.
    try:
        roasted = groq_client.rewrite_readme(original, meanness=meanness, length=length)
    except groq_client.GroqRateLimited as exc:
        headers = {"Retry-After": exc.retry_after} if exc.retry_after else None
        return JSONResponse(
            status_code=exc.status, content={"error": exc.message}, headers=headers
        )
    except groq_client.GroqError as exc:
        return JSONResponse(status_code=exc.status, content={"error": exc.message})

    result = {"repo": repo, "original": original, "roasted": roasted}
    _cache.set(cache_key, result)
    return result


app.include_router(router)          # /health, /rewrite  (reverse-proxied form)
app.include_router(router, prefix="/api")  # /api/health, /api/rewrite (standalone)


# Serve the static frontend at the root. Mounted last so /health and /rewrite
# (and their /api-prefixed forms) take precedence. html=True serves index.html.
if _PUBLIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(_PUBLIC_DIR), html=True), name="static")
