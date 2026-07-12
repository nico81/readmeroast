"""GitHub README extraction: parse a repo URL and fetch its raw README."""

from __future__ import annotations

import os
import re

import httpx

# GitHub returns the raw README content (no base64 to decode) with this Accept.
_RAW_ACCEPT = "application/vnd.github.raw"
_USER_AGENT = "readme-roast"

# Cap on README size we forward downstream (chars). Keeps huge files from
# blowing the token budget; groq_client truncates further if needed.
MAX_README_CHARS = 200_000


class GitHubError(Exception):
    """Base class for GitHub extraction errors.

    Carries an HTTP-ish status so main.py can map it to a response.
    """

    status = 502

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class BadRepoURL(GitHubError):
    status = 400


class RepoNotFound(GitHubError):
    status = 404


class RepoForbidden(GitHubError):
    """Private repo or rate limit hit."""

    status = 403


# owner/repo where each part is a valid-ish GitHub name segment.
_OWNER_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def parse_repo(url: str) -> tuple[str, str]:
    """Extract (owner, repo) from a variety of input formats.

    Accepts:
      - https://github.com/owner/repo  (with/without .git, trailing slash)
      - http://github.com/owner/repo, github.com/owner/repo
      - bare owner/repo
    """
    if not url or not url.strip():
        raise BadRepoURL("Please provide a repository URL.")

    text = url.strip()

    # Strip a leading scheme if present.
    text = re.sub(r"^[a-zA-Z]+://", "", text)
    # Strip a leading github.com host (and optional www.).
    text = re.sub(r"^(www\.)?github\.com/", "", text)
    # Drop trailing slash and a trailing .git.
    text = text.rstrip("/")
    if text.endswith(".git"):
        text = text[: -len(".git")]

    if not _OWNER_REPO_RE.match(text):
        raise BadRepoURL(
            f"Couldn't read a repo out of that. Try owner/repo or a "
            f"github.com URL. (got: {url!r})"
        )

    owner, repo = text.split("/", 1)
    return owner, repo


def fetch_readme(owner: str, repo: str) -> str:
    """Fetch the raw README markdown for owner/repo.

    Raises RepoNotFound (404), RepoForbidden (403/private/rate-limit), or
    GitHubError for other failures.
    """
    headers = {
        "Accept": _RAW_ACCEPT,
        "User-Agent": _USER_AGENT,
    }
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"token {token}"

    url = f"https://api.github.com/repos/{owner}/{repo}/readme"

    try:
        resp = httpx.get(url, headers=headers, timeout=20.0, follow_redirects=True)
    except httpx.HTTPError as exc:
        raise GitHubError(f"Couldn't reach GitHub: {exc}") from exc

    if resp.status_code == 404:
        raise RepoNotFound(
            f"No README found for {owner}/{repo} (repo or README doesn't exist)."
        )
    if resp.status_code == 403:
        # Could be a private repo or the 60 req/hour unauthenticated limit.
        remaining = resp.headers.get("x-ratelimit-remaining")
        if remaining == "0":
            raise RepoForbidden(
                "GitHub rate limit reached (60 requests/hour without a token). "
                "Try again later or set GITHUB_TOKEN."
            )
        raise RepoForbidden(
            f"GitHub refused access to {owner}/{repo} (private repo?)."
        )
    if resp.status_code != 200:
        raise GitHubError(
            f"GitHub returned {resp.status_code} for {owner}/{repo}."
        )

    text = resp.text
    if len(text) > MAX_README_CHARS:
        text = text[:MAX_README_CHARS]

    if not text.strip():
        raise RepoNotFound(f"README for {owner}/{repo} is empty.")

    return text


def get_readme(url: str) -> tuple[str, str]:
    """Convenience: parse the URL and fetch the README.

    Returns (repo_full_name, readme_markdown).
    """
    owner, repo = parse_repo(url)
    readme = fetch_readme(owner, repo)
    return f"{owner}/{repo}", readme
