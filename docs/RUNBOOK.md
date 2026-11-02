# s3VecUI runbook (internal, single host)

Target: one laptop or internal VM, one uvicorn process, reached only over a trusted network or a TLS-terminating proxy. Not hardened for the public internet.

## 1. Install

```bash
git clone https://github.com/ozlerhakan/s3VecUI.git && cd s3VecUI
uv sync                      # Python 3.12, boto3[crt] included (needed for `aws login` profiles)
```

`s3vecui/static/app.css` is committed; the Tailwind binary (`bin/tailwindcss`) is only needed when editing templates.

## 2. Configure

Create `.env` (gitignored) and `source` it, or export in the service environment:

| Var | Set to | Why |
|---|---|---|
| `SECRET_KEY` | `python3 -c 'import secrets;print(secrets.token_hex(32))'` | Without it the key is regenerated on every start and all sessions are invalidated. |
| `DB_PATH` | absolute path, e.g. `/var/lib/s3vecui/s3vecui.db` | Default is relative to the working directory. |
| `ALLOW_SIGNUP` | `1` until accounts exist, then `0` | Anyone who can reach the port can register while it is `1`. |
| `DEFAULT_REGION` | your main region | Pre-selected until a user picks one. |
| `SESSION_MAX_AGE` | seconds (default 86400) | Rolling; the cookie is refreshed on each request. |
| `AWS_CONFIG_FILE` | optional | Profiles are read from here (default `~/.aws/config`). Only named profiles are offered; `default` is never used. |

AWS access is **host-level**: every app user can act as any profile on the host. App login only gates the UI; it is not AWS authorization. Give the host's profiles no more than `docs/iam-policy.json` (also shown in-app under Permissions). Use read-only profiles unless writes are intended.

## 3. Run

```bash
uv run uvicorn s3vecui.main:app --host 127.0.0.1 --port 8000
```

- Bind to `127.0.0.1` and front it with Caddy/nginx for TLS, or bind to `0.0.0.0` only on a trusted LAN/VPN.
- Behind a proxy add `--proxy-headers --forwarded-allow-ips=<proxy ip>`.
- Do not use `--reload` (that is `make dev`).
- Multiple `--workers` work (SQLite handles it) but the boto3 client cache and credential state are per process.
- Logs go to stdout (uvicorn access + error logs). There is no `/healthz`; a liveness probe can `GET /login` and expect 200.

First start: open `http://host:8000/signup`, create accounts, then set `ALLOW_SIGNUP=0` and restart.

## 4. Upgrade

```bash
git pull
uv sync
# restart the process
```

Schema changes are applied with `create table if not exists` on startup; there are no migrations, so a downgrade that needs a schema change requires restoring the backup.

## 5. Backup / restore

The only state is the SQLite file (`users`, `console_history`).

```bash
sqlite3 "$DB_PATH" ".backup '/backup/s3vecui-$(date +%F).db'"     # safe while running
cp /backup/s3vecui-2026-11-02.db "$DB_PATH"                         # restore: stop the process first
```

Sessions live in the signed cookie, not the DB; restoring does not log anyone out.

## 6. User management

There is no admin UI. Use `sqlite3 "$DB_PATH"`:

```sql
select id, username, created_at from users;
delete from users where username = 'alice';          -- console_history cascades
```

Reset a password: delete the user, temporarily set `ALLOW_SIGNUP=1`, re-register, set it back to `0`.
Deleting a user does not end an active session until the cookie expires (`SESSION_MAX_AGE`); rotate `SECRET_KEY` to log everyone out immediately.

## 7. Rotating `SECRET_KEY`

Change the env var and restart. All users are logged out; no data is lost.

## 8. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| "Choose profile" toast / 409 on every page | Session has no profile, or the profile was removed from `~/.aws/config` | Connection pill → pick a profile → Test → Save |
| Profile missing from the dropdown | It is `default`, or lives in `~/.aws/credentials` only | Add a named `[profile x]` section to the config file |
| "Missing Dependency … botocore[crt]" | `boto3[crt]` not installed | `uv sync` (it is in `pyproject.toml`) |
| "Unable to locate credentials" / expired token after Test | `aws login` or SSO session on the host expired | Run `aws login --profile x` (or `aws sso login`) on the host as the service user; if the error persists, restart the process to drop the cached client |
| AccessDenied | Host profile lacks `s3vectors:*` actions | Compare with `docs/iam-policy.json` |
| Everyone logged out after restart | `SECRET_KEY` unset | Set it (§2) |
| Editors render as plain textareas | esm.sh unreachable from the browser | Expected fallback; JSON still works, no highlighting |
| Styles look stale after `make css` | `app.css` is served with `?v=<mtime>` | Restart the process |

Request IDs for AWS support are shown in the Console result header and in `ResponseMetadata` of any error toast's details.

## 9. Demo data

Creates real AWS resources; only run deliberately:

```bash
uv run python scripts/seed.py --profile <p> --region us-east-1 --yes
```

Without `--yes` it is a dry run. Delete the bucket and index from the UI (type-to-confirm) when done.
