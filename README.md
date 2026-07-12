# readme roast

your readme, but like a human wrote it at 2am.

live at **[readmeroast.com](https://readmeroast.com)**.

so everyone's readmes are written by AI now. perfectly formatted, "🚀 Features",
"blazingly fast", seven levels of nested bullet points. this does the opposite:
you paste a repo, it grabs the readme and rewrites it like a normal tired person
would've bashed it out in a hurry. lowercase, a bit sloppy, no marketing crap.
output's always in english even if the original isn't.

yes, this readme is written in that same voice. figured it'd be weird otherwise.

## how it works

nothing clever.

1. you paste a github url (or just `owner/repo`)
2. it pulls the raw readme from the github api
3. it ships that to [groq](https://groq.com) (free tier, openai-compatible) with
   a system prompt that tells the model to act like a lazy human, not an AI
4. you get the uglified version back, side by side with the original

there are two knobs: **how mean** (low / medium / high) and **how long**
(short / medium / long). results get cached per repo+knobs so we don't keep
hammering groq for the same thing.

the actual roast prompt lives in [`app/prompt.py`](app/prompt.py) — that's the
whole trick really.

## run it yourself

you'll need python 3.11+ and a groq api key (free, no card, grab one at
[console.groq.com](https://console.groq.com)).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

cp .env.example .env
# open .env and paste your GROQ_API_KEY

.venv/bin/uvicorn app.main:app --reload
```

then open http://127.0.0.1:8000. done.

### env

```
GROQ_API_KEY=gsk_...                      # required
GROQ_MODEL=llama-3.3-70b-versatile        # optional, this is the default
# GITHUB_TOKEN=ghp_...                     # optional, raises the github rate limit
```

the key is server-side only, it never touches the browser.

## api

if you just want the json:

```bash
curl -s http://127.0.0.1:8000/api/rewrite \
  -X POST -H 'Content-Type: application/json' \
  -d '{"url": "octocat/Hello-World", "meanness": "medium", "length": "medium"}'
```

```
POST /api/rewrite  {"url": "...", "meanness": "low|medium|high", "length": "short|medium|long"}
   -> {"repo": "owner/name", "original": "<md>", "roasted": "<md>"}
GET  /api/health   -> {"ok": true}
```

`meanness` and `length` are optional (both default to `medium`). bad values just
fall back to medium instead of erroring.

## deploy

it's a plain FastAPI app, deploy it however you like: serve `public/` as static
files, run `uvicorn app.main:app` on localhost, and stick a reverse proxy in
front that serves the frontend and proxies `/api/` through to uvicorn. tls at
the proxy. run uvicorn under something that restarts it (systemd, whatever).

## stack

python + fastapi + uvicorn, httpx for the http calls, groq for the generation.
frontend is vanilla html/css/js, no build step. that's it.

more detail on the design decisions in [DESIGN.md](DESIGN.md).

## license

MIT. see [LICENSE](LICENSE).
