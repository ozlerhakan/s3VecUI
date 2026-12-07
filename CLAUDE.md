# s3VecUI

Self-hosted web UI for AWS S3 Vectors (all 22 `s3vectors` ops) with a boto3 + AWS CLI code panel on every operation.
Stack: Python 3.12, FastAPI, Jinja2, HTMX 2, Alpine.js 3, Tailwind v4 (standalone CLI, no Node), CodeMirror 6 via esm.sh.

## Commands

```
uv sync                                   # deps (boto3[crt] needed for `aws login` profiles)
make dev                                  # uvicorn s3vecui.main:app --reload  → http://127.0.0.1:8000
make css                                  # rebuild s3vecui/static/app.css (bin/tailwindcss, gitignored; see Makefile)
make test                                 # ruff check + pytest (Stubber-based, no AWS)
AWS_PROFILE=<profile> uv run pytest -m live        # read-only smoke tests against real AWS; fails fast if unset
uv run python scripts/seed.py --profile X --yes     # user-run: creates bucket/index/random vectors
```

Env: `SECRET_KEY` (random per start if unset → sessions reset on restart), `DB_PATH` (sqlite, default `s3vecui.db`), `ALLOW_SIGNUP` (default on), `DEFAULT_REGION` (default `us-east-1`), `SESSION_MAX_AGE` (seconds, default 86400 = 1 day, rolling).

## Architecture

| File | Owns |
|---|---|
| `main.py` | app factory, `render()` / `fragment()` / `toast()` / `redirect()`, exception handlers, CSRF token middleware, router registration |
| `deps.py` | `require_user`, `csrf_check` (router-level deps), `client` (boto3 s3vectors for the session's profile/region) |
| `aws.py` | region list, `profiles()` (named profiles from `~/.aws/config` only; no `default`), cached boto3 client per `(profile, region, service)` behind a lock |
| `snippets.py` | `build_snippet(op, kwargs, profile, region)` → `{op, python, cli, params}`; `MODEL`/`OPS` from botocore's service model |
| `console.py` | op groups, `CONSOLE_TEMPLATES`, `MUTATING`, `run()`, float-array `collapse()` |
| `vectors.py` | vector/metadata/batch parsing, dimension check, chunking, field/stat helpers |
| `routers/*` | one per screen; `_common.py` has shared form→kwargs helpers |
| `templates/` | `layout.html` (shell), `partial.html` (HX content-only), `macros.html` (icons, modal, drawer, code_panel, snippet_live) |
| `static/` | `input.css` (Tailwind source + component classes) → `app.css` (built, committed); `app.js` (dark mode, toasts, `S3V.setValue`); `editor.js` (CodeMirror mount, ESM) |

## Conventions

- **HX render rule**: page handlers call `render(request, tmpl, **ctx)`. If `HX-Request: true` (and not a history restore) the template extends `partial.html` (content block only), else `layout.html`. Templates must use `{% extends base %}`. Fragments (modals, rows, drawers) use `fragment()` and never extend.
- **Navigation**: tabs/pagination/sidebar links are `hx-get` + `hx-target="#content"` + `hx-push-url="true"`. Modals render into `#modal`, drawers into `#drawer`, toasts into `#toasts`.
- **Mutations** (create/delete/put/mode/policy) end with `flash()` + `redirect()` → `HX-Redirect` full reload. Tag add/remove returns the refreshed `tags.html` fragment instead.
- **Errors**: raise `UserError` for validation; `ClientError`/`BotoCoreError` are handled centrally. For HX requests all three become a toast fragment with `HX-Retarget: #toasts` (status 200 so htmx swaps); otherwise `error.html`. Never catch `ClientError` in a router unless the UI genuinely tolerates the failure (console context lists, missing bucket policy).
- **Snippet parity rule**: the code panel is rendered from the *same kwargs dict* passed to boto3. Every form has a `_x_kwargs(...)` builder used by both the action handler and its `/snippet` endpoint. Never hand-write a snippet. Stubber tests assert exact kwargs, which is what proves the panel matches the call.
- **Code panel on forms**: `m.snippet_live(url, form_id, snippet)` posts the form to `…/snippet` on `change`. CodeMirror editors dispatch `change` on blur and keep the hidden textarea in sync; `S3V.setValue(textarea, text)` updates both.
- **CSRF**: token in session, sent as `X-CSRF-Token` via `hx-headers` on `<body>` and as hidden `csrf` input on plain forms. Checked by `csrf_check` on every non-GET.
- **Profiles**: no default-chain fallback. `aws.s3v()` raises `NoProfile` (→ 409 / toast with "Choose profile") unless the session profile is in `aws.profiles()`; `POST /connection` rejects anything else. Tests get a profile via the `connected` fixture (temp `AWS_CONFIG_FILE`, `s3v` depends on it).
- **Route handlers are sync `def`** (threadpool); boto3 config is `read_timeout=30`, standard retries ×3.
- **Destructive UI**: bucket/index delete = type-to-confirm modal; vector delete = two-step POST (first returns a key-list confirm modal, second sends `confirm=1`); console mutating ops need the checkbox.
- **Full-text / hybrid search** (ENHANCED indexes only): searchable keys live in `metadataConfiguration.textSearchConfigurations` (set at create, or add/remove on the Info tab via `UpdateMetadataConfiguration`; status `BUILDING` → `ACTIVE`). The query form renders one `text_key` (hidden) + `text` input pair per ACTIVE key; `_kwargs` zips the two lists into `queryTexts`. Empty vector + text = full-text only (`queryVector` and `returnDistance` omitted); `returnScores` is only sent with `queryTexts`. Never render one of the pair without the other (e.g. a disabled input) or the lists misalign.
- `returnData` is off by default in the explorer; drawer shows first 16 floats; console collapses float arrays > 16.
- Tailwind v4: component classes live in `input.css` under `@layer components`; `@apply` cannot reference other custom classes, so variants repeat the base utilities. Never list two utilities for the same property in one `@apply` (e.g. `bg-surface bg-accent`): Tailwind orders them itself, not by source order. Dark mode = `.dark` on `<html>`, applied only when `localStorage.theme === 'dark'` (light by default; OS preference is ignored). `app.css` is linked with `?v=<mtime>`; restart the dev server after `make css` so the version changes.
- Tables with long text cells inside an `overflow-hidden` card need `table-fixed` + explicit column widths + `truncate`, or the action column gets clipped (console history).
- Console history: last 10 runs per user in `console_history` (sqlite), deduped on op+params, updated via `hx-swap-oob` from `console/result.html`.

## Tests

- **No AWS writes from tests or from Claude.** Tests use `botocore.stub.Stubber` via the `s3v` fixture in `tests/conftest.py` (client injected into `aws._clients`). Stubber validates both request kwargs and response shapes against the service model (e.g. `QueryVectors` responses need `distanceMetric`; names need ≥3 chars).
- `tests/test_live.py` (`-m live`, deselected by default) is read-only: list buckets + console `ListVectorBuckets`. Writes to AWS are only ever done by the user via `scripts/seed.py --yes`.
- Jinja autoescapes; assert on `text(r)` (html-unescaped) when checking JSON/snippet content in responses.

## Landmines

- Jinja's `tojson` does not escape double quotes. Only use it inside **single-quoted** attributes (`:disabled='v !== {{ x | tojson }}'`, `hx-vals='…'`). Inside a double-quoted attribute it silently breaks the attribute; this once left the index-delete button enabled. Destructive handlers therefore also verify the typed name (`confirm_name`) server-side.

- `@app.middleware("http")` must be registered *before* `SessionMiddleware` so it runs inside the session (Starlette wraps in reverse order).
- Template kwargs are merged into `ctx()`; don't name a context var `base`, `request`, `user`, `profile`, `region`, `csrf`, `flash`.
- CodeMirror modules come from esm.sh with caret ranges (`@^6.0.0`) so they dedupe to the same `@codemirror/state` as the `codemirror` meta-package; pinning exact versions breaks extensions with "Unrecognized extension value". If esm.sh is unreachable, editors fall back to plain textareas.
- `aws` CLI snippets switch to `--cli-input-json file://input.json` when params exceed ~1.5 KB.
