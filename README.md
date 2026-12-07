<p align="center">
  <h1 align="center">s3VecUI</h1>
  <p align="center"><strong>The missing dashboard for AWS S3 Vectors.</strong></p>
  <p align="center">Browse, explore, query — and copy the exact boto3 / CLI code for every click.</p>
</p>

<p align="center">
  <img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white">
  <img alt="HTMX" src="https://img.shields.io/badge/HTMX-2-3366CC">
  <img alt="Self-hosted" src="https://img.shields.io/badge/self--hosted-yes-success">
  <img alt="No Node" src="https://img.shields.io/badge/node_required-no-lightgrey">
  <a href="LICENSE"><img alt="MIT" src="https://img.shields.io/badge/license-MIT-blue"></a>
</p>

---

## 🧡 Why we built it

S3 Vectors ships with an API and no console worth the name. Every look at your data means another throwaway `boto3` script. **s3VecUI** gives you the Qdrant‑dashboard / OpenSearch‑Discover experience for S3 Vectors — and teaches you the API while you click, because every screen shows the code it just ran.

## 🚀 What you get

- 🧭 **Vector explorer** — page through an index, see which metadata keys exist (type + coverage), pin them as columns, open any vector in a drawer with stats and a *Query similar* button.
- 🔎 **Similarity search for humans** — paste a vector or pick a key for *more like this*, add a metadata filter from one‑click examples, read results with distance bars.
- 🔀 **Full‑text & hybrid search** — mark metadata keys as text‑searchable (BM25) on ENHANCED indexes, then query by text alone or text + vector (RRF‑fused) with per‑field scores.
- 💻 **Code on every operation** — the exact `boto3` call **and** `aws s3vectors` CLI command, generated from the same kwargs that were sent. Copy it, or open it in the Console.
- 🖥️ **Dev Tools console** — all 22 S3 Vectors operations, prefilled JSON templates, `⌘⏎` to run, pretty responses, request IDs, last‑10 history.
- 🛡️ **Hard to shoot yourself** — type‑the‑name confirmations for bucket/index deletion, key list before deleting vectors, explicit checkbox for mutating console ops. All enforced server‑side.
- 🔁 **Any profile, any region** — pick from `~/.aws/config` in the top bar; *Test* shows the caller identity before you save.
- 🌗 **Light by default, dark on demand** — dense tables, mono keys, keyboard‑friendly.

## 📸 Tour

**Vector explorer** — metadata fields on the left with type and coverage, vectors on the right.

![Vector explorer with field sidebar](images/02.png)

**Bucket → Indexes** — dimension, metric and mode per index.

![Bucket indexes](images/01.png)

**Create bucket** — encryption, tags, and the `CreateVectorBucket` code it will run.

![Create bucket modal](images/07.png)

**Vector drawer** — metadata as table or JSON, vector stats, *Query similar*.

![Vector drawer](images/04.png)

**Edit vector** — key, floats, metadata JSON; `PutVectors` code underneath.

![Edit vector](images/03.png)

**Console** — any operation as boto3 kwargs, pretty response, request ID, history.

![Console](images/05.png)

**Permissions** — IAM actions per screen and a minimal policy to copy.

![Permissions](images/06.png)

## 🎬 Try it in 60 seconds

```bash
git clone https://github.com/ozlerhakan/s3VecUI.git && cd s3VecUI
uv sync
make dev            # → http://127.0.0.1:8000
```

1. **Sign up** — local account in SQLite, nothing to do with AWS.
2. **Connect** — click the pill in the top bar, pick a profile + region, hit *Test*, then *Save*.
3. **Browse** — open *Buckets*. Empty? The empty state hands you the `create_vector_bucket` code.

Want demo data? Nothing is ever written to AWS without `--yes`:

```bash
uv run python scripts/seed.py --profile my-profile --region us-east-1 --yes
```

## 🔩 Under the hood

Python 3.12 · FastAPI · Jinja2 · HTMX · Alpine.js · Tailwind v4 (standalone CLI) · CodeMirror 6 · boto3

No bundler, no Node, no SPA. Pages are server‑rendered, HTMX swaps the content area, Alpine handles modals and toggles. One process, one SQLite file.

## ⚙️ Configuration

| Env var | Default | What it does |
|---|---|---|
| `SECRET_KEY` | random per start | Signs the session cookie. Set it or logins reset on restart. |
| `DB_PATH` | `s3vecui.db` | SQLite file for users and console history. |
| `ALLOW_SIGNUP` | `1` | Set `0` to close registration after creating your account. |
| `DEFAULT_REGION` | `us-east-1` | Region used until you pick one. |
| `SESSION_MAX_AGE` | `86400` | Session lifetime in seconds (rolling). |

Only named profiles from `~/.aws/config` (or `AWS_CONFIG_FILE`) are offered; `default` and the bare credential chain are not, and no AWS call is made until a profile is picked. `aws login` profiles work out of the box (`boto3[crt]` is included). Minimal IAM policy: `docs/iam-policy.json`, also shown in‑app under **Permissions**. Running it for a team? See `docs/RUNBOOK.md`.

## 🧪 For contributors

```bash
make test                                     # ruff + pytest (botocore Stubber, zero AWS calls)
AWS_PROFILE=my-profile uv run pytest -m live  # read‑only smoke test against a real account
make css                                      # rebuild Tailwind after editing templates
```

Tests assert the exact kwargs sent to boto3 — which is also what proves the code panel never drifts from the real call. Architecture and conventions live in `CLAUDE.md`.

## ❓ FAQ

**Is this an official AWS tool?** No. It's a community UI on top of the public `s3vectors` API.

**Does it store my AWS keys?** No. Only the profile *name* and region live in your session cookie; boto3 is asked for credentials on each call.

**What about regions the dropdown doesn't list?** Type any region name; the field is free text.

---

<p align="center">Made for people who want to <em>see</em> their vectors instead of writing one‑off scripts.</p>
