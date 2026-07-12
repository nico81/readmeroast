# readme roast

your readme, but like a human wrote it at 2am.

**[readmeroast.com](https://readmeroast.com)** ← paste a repo, watch its dignity leave.

![readme roast](docs/screenshot.png)

## the problem

every readme on github now reads like it's applying for a job. "🚀 Features".
"blazingly fast". "seamlessly integrates". "empowering developers to unlock".
nobody talks like this. nobody has ever talked like this. an AI wrote it, another
AI will summarize it, and somewhere a real person just wanted to know which
command to run.

so this does the opposite. you paste a repo, it yanks the readme out and rewrites
it the way an actual tired human would've — the one who built the thing, can't be
bothered to sell it to you, and mildly resents that you're making them explain it
again. lowercase. no buzzwords. no emoji. the occasional "it works, trust me".

yes this readme is written in that voice. no, it's not going to apologize for it.

## exhibit A

here's what it did to [iContainer](https://github.com/nico81/iContainer) — a
perfectly nice 201-star macos app — cranked to `savage`. the author picked this
one himself, which tells you something.

> # icontainer, because you clearly need another container manager
>
> so icontainer is a native macos app for managing apple container workloads,
> which is just a fancy way of saying it does the same stuff as every other
> container manager out there. it's built with swiftui on top of the official
> `container` cli, because who doesn't love a good cli.
>
> ## notable bits, if you care
>
> icontainer has some other features that might be worth mentioning, like ai log
> analysis (because who doesn't love a good ai buzzword) and a menu bar extra
> that lets you control your containers without opening the main window.
>
> ## building from source, if you're a glutton for punishment
>
> just clone the repo, open the xcode project, and build away. just don't say i
> didn't warn you.

that's the whole product. paste, wince, copy.

## how it (barely) works

nothing clever, don't get excited.

1. you paste a github url (or just `owner/repo`)
2. it pulls the raw readme off the github api
3. it hands that to [groq](https://groq.com) with a system prompt that basically
   says "you are a tired human, NOT an AI, stop trying to impress anyone"
4. you get the deflated version back, side by side with the original it just
   defeated

two knobs: **how mean** (`mild` → `savage`) and **how long** (`short` → `long`).
results get cached per repo+knobs, because bugging groq's free tier twice for the
same repo is rude.

the entire trick is one prompt: [`app/prompt.py`](app/prompt.py). that's it.
that's the codebase's whole personality in about 20 lines.

## run it yourself

you'll need python 3.11+ and a groq api key (free, no card, no catch, apparently:
[console.groq.com](https://console.groq.com)).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

cp .env.example .env
# open .env, paste your GROQ_API_KEY, resist the urge to commit it

.venv/bin/uvicorn app.main:app --reload
```

open http://127.0.0.1:8000. that's the setup. i'm not going to pad it out with a
"troubleshooting" section, figure it out.

### env

```
GROQ_API_KEY=gsk_...                      # required, obviously
GROQ_MODEL=llama-3.3-70b-versatile        # optional, this is the default
# GITHUB_TOKEN=ghp_...                     # optional, raises the github rate limit
```

the key lives server-side only. it never touches the browser. this is the one
thing this project takes seriously.

## api

if you'd rather skip the pretty page:

```bash
curl -s http://127.0.0.1:8000/api/rewrite \
  -X POST -H 'Content-Type: application/json' \
  -d '{"url": "octocat/Hello-World", "meanness": "high", "length": "medium"}'
```

```
POST /api/rewrite  {"url": "...", "meanness": "low|medium|high", "length": "short|medium|long"}
   -> {"repo": "owner/name", "original": "<md>", "roasted": "<md>"}
GET  /api/health   -> {"ok": true}
```

`meanness` and `length` are optional (both default to `medium`). feed it garbage
values and it quietly falls back to medium instead of throwing a tantrum.

## deploy

it's a plain FastAPI app, put it wherever. serve `public/` as static files, run
`uvicorn app.main:app` on localhost, shove a reverse proxy in front that serves
the frontend and proxies `/api/` to uvicorn, terminate tls there, and run uvicorn
under something that restarts it when it inevitably falls over. you know how this
goes.

## stack

python + fastapi + uvicorn, httpx for the http, groq for the actual mean part.
frontend is vanilla html/css/js — no build step, no framework, no 400mb of
node_modules. shocking, i know.

design notes (translated back into full sentences) live in [DESIGN.md](DESIGN.md).

## license

MIT. see [LICENSE](LICENSE). do whatever, just don't pretend you wrote the prompt.
