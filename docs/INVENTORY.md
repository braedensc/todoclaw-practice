# INVENTORY.md — Stack, Accounts & Secrets Tracker

A single **at-a-glance** map of the whole TodoClaw stack: every technology, every account, every
environment variable / secret **by name**, where each one lives, and the automated processes that
tie them together. It's the "single pane of glass" for an audit, a key rotation, or onboarding a new
environment.

**Scope:** names and locations only — **no secret _values_ ever live here** (or anywhere in git).
Real values live in the dashboards / secret stores listed below; local ones live in `.env.local`
(gitignored). This doc is the index; [`SERVICES.md`](SERVICES.md) is the narrative reference with
the _why_, provisioning steps, and runbooks. When they disagree, treat this as the roster and
SERVICES.md as the detail — and fix whichever is stale in the same PR.

> Nothing here is a secret: it's variable **names**, public identifiers (project ref, public URLs),
> and pointers to where the real values are kept. That's the whole point of the "no values" rule.

---

## 1. Production coordinates

| Thing | Value | Notes |
|---|---|---|
| Frontend (prod) | `https://todoclaw-psi.vercel.app` | Vercel Hobby, default `*.vercel.app` subdomain |
| Backend (prod) | `https://hknmhkzumkjhylxclrcy.supabase.co` | Supabase project ref `hknmhkzumkjhylxclrcy` |
| Repo | `github.com/braedensc/todoclaw` | public |
| Custom domain | _none yet_ | served on provider subdomains; a custom domain would touch a registrar + `ALLOWED_ORIGIN` |
| Local dev backend | `http://127.0.0.1:54321` (API), `:54323` (Studio), `:54324` (Mailpit) | `supabase start` (Docker) |

---

## 2. Services & accounts

Everything the app depends on across the stack. Dashboards are where you'd rotate a key or check
usage. Billing posture: **only Anthropic can actually charge you** — Supabase Free and Vercel Hobby
_pause_ a resource at the limit instead of billing (§5).

| Service | What it does for TodoClaw | Account / login | Dashboard | Tier |
|---|---|---|---|---|
| **GitHub** | Source repo, CI (Actions), branch protection, secret scanning, Dependabot | `braedensc` (`gh` CLI: `repo, workflow, read:org, gist`) | [repo](https://github.com/braedensc/todoclaw) | Public repo → free Actions + security scanning |
| **Supabase** | Entire backend: Postgres, Auth, RLS, Realtime, Edge Functions (Deno) | owner account | [project](https://supabase.com/dashboard/project/hknmhkzumkjhylxclrcy) | Free (pauses, never bills) |
| **Vercel** | Hosts + deploys the frontend; sets security headers/CSP | owner account (GitHub OAuth) | [dashboard](https://vercel.com/dashboard) | Hobby (pauses, never bills) |
| **Anthropic** | Plan My Day + BabyClaw chat (server-side only, owner's key) | owner account | [console](https://console.anthropic.com) | **Pay-per-use — the only billable service.** Bounded by in-app $20/mo kill-switch |
| **Sentry** | Frontend error monitoring (DSN-gated; off unless configured) | owner account | [sentry.io](https://sentry.io) | Free/developer; MCP registered user-scoped |
| **Web Push (VAPID)** | Opt-in morning/evening push notifications | no account — self-generated VAPID keypair | browser push services (Apple/Google/Mozilla) | Free, no account/billing |
| **npm registry** | Frontend + tooling packages | none (public) | [npmjs.com](https://www.npmjs.com) | Free public |
| **JSR** | Deno std-lib modules for Edge Functions | none (public) | [jsr.io](https://jsr.io) | Free public |
| **Docker / Docker Hub** | Runs the local Supabase stack; backup job's `postgres:17-alpine` image | Docker Desktop (local) | [hub.docker.com](https://hub.docker.com) | Free (anon pull limits) |
| **Email / SMTP** | Auth email (confirm / reset / dashboard invite) | Supabase built-in default sender | via Supabase Auth | ⚠️ built-in is heavily rate-limited; a real SMTP provider is a future upgrade if volume grows |

**Not currently provisioned (flagged for the future):** a custom domain/registrar; a dedicated
transactional-email provider (SendGrid/Postmark/Resend); Cloudflare Turnstile CAPTCHA (only relevant
if public sign-up is ever opened — it isn't).

---

## 3. Secrets & configuration variables

The master roster of all 31 variables, grouped by **where each is stored**. "Kind" is
**secret** (never expose) vs **public/config** (safe to ship — RLS + server-side gates are the real
guards). Values live only in the store named; this table is names + purpose.

### Store legend
| Store | Where you set it |
|---|---|
| `Vercel env` | Vercel → Project → Settings → Environment Variables (baked into the frontend build) |
| `.env.local` | local dev only, gitignored (mirror of the `Vercel env` values, local Supabase) |
| `Supabase secret` | `supabase secrets set …` on the prod project (Edge Functions) — **never in CI/repo** |
| `GH secret` / `GH var` | GitHub → Settings → Secrets and variables → Actions |
| `platform` | auto-injected into every Edge Function by Supabase (you never set these) |
| `build` | auto-injected by Vercel at build time (you never set these) |

### 3a. Frontend — `Vercel env` + `.env.local` (all public; every `VITE_*` ships in the bundle)
| Variable | Kind | Service | Purpose / notes |
|---|---|---|---|
| `VITE_SUPABASE_URL` | public | Supabase | Project URL the SPA talks to. = `SUPABASE_URL` (different name) |
| `VITE_SUPABASE_ANON_KEY` | public | Supabase | Anon API key; RLS is the real guard. = `SUPABASE_ANON_KEY` |
| `VITE_SENTRY_DSN` | public | Sentry | Ingest DSN (a public URL). Unset ⇒ Sentry off (app no-ops) |
| `VITE_VAPID_PUBLIC_KEY` | public | Web Push | Public half of the VAPID pair. Unset ⇒ notifications "not configured" |

_No `VITE_OWNER_USER_ID`: the owner's identity is server-only. The frontend reveals the owner UI by asking the `admin` Edge Function's `whoami` action, so the owner's user id never ships in the bundle._

### 3b. Build-time — Vercel-injected (public)
| Variable | Kind | Service | Purpose / notes |
|---|---|---|---|
| `VERCEL_GIT_COMMIT_SHA` | public | Vercel | → Sentry `release` tag (baked as `__GIT_COMMIT_SHA__`) |
| `VERCEL_ENV` | public | Vercel | → Sentry `environment` tag (production/preview) |

### 3c. Supabase Edge Function secrets — `supabase secrets set` (set once on the prod project)
| Variable | Kind | Service | Purpose / notes |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | **secret** | Anthropic | The owner's AI key. Used by plan-my-day / ai-chat / dispatch-messages |
| `ALLOWED_ORIGIN` | public | Edge CORS | CORS allow-list (the prod origin). Defaults to `localhost:5173` when unset |
| `OWNER_USER_ID` | config (a user id) | app | **The real owner gate** for `generate-invite` + `admin` (incl. `whoami`). Unset ⇒ nobody is owner (safe) |
| `VAPID_PUBLIC_KEY` | public | Web Push | Public key (matches `VITE_VAPID_PUBLIC_KEY`) |
| `VAPID_PRIVATE_KEY` | **secret** | Web Push | Signs push messages. Unset ⇒ push skipped (inbox still persists) |
| `VAPID_SUBJECT` | public | Web Push | `mailto:` / URL identifying the push sender |
| `DISPATCH_SECRET` | **secret** | app | The **only** caller gate for `dispatch-messages`. Must equal the `GH secret` of the same name |
| `AI_SPEND_ALERT_WEBHOOK_URL` | **secret** | Slack/Discord/relay | One-off POST when a user crosses the spend alert threshold. Unset ⇒ no-op |

### 3d. Supabase platform-injected (you never set these)
| Variable | Kind | Purpose / notes |
|---|---|---|
| `SUPABASE_URL` | public | Same value as `VITE_SUPABASE_URL`; also a `GH var` for keep-alive |
| `SUPABASE_ANON_KEY` | public | Same value as `VITE_SUPABASE_ANON_KEY`; also a `GH secret` (for log masking) |
| `SUPABASE_SERVICE_ROLE_KEY` | **secret** | RLS-bypass admin key. Fenced to `_shared/admin.ts`; never in frontend/CI. Has **no table DML** — all system access goes through `SECURITY DEFINER` RPCs |

### 3e. GitHub Actions — Secrets
| Variable | Kind | Used by | Purpose / notes |
|---|---|---|---|
| `BACKUP_DATABASE_URL` | **secret** | backup + deploy | Session-pooler Postgres DSN (contains DB password). Backup reads it; migrations reuse it |
| `BACKUP_GPG_PASSPHRASE` | **secret** | backup | AES-256 passphrase to encrypt the daily dump. **Lose it ⇒ backups undecryptable** |
| `SUPABASE_ACCESS_TOKEN` | **secret** | deploy | Supabase personal access token for the function-deploy Management API |
| `SUPABASE_ANON_KEY` | public value, stored as secret | keepalive | Prod anon key (secret only for log-masking hygiene) |
| `DISPATCH_SECRET` | **secret** | notify | Same value as the Supabase secret — the dispatcher's caller gate. The pg_cron tick (§4a) reads the same value from Vault under the name `dispatch_secret` |

### 3f. GitHub Actions — Variables
| Variable | Kind | Used by | Purpose / notes |
|---|---|---|---|
| `SUPABASE_PROJECT_REF` | public | deploy | Prod ref `hknmhkzumkjhylxclrcy` — selects the project to deploy |
| `SUPABASE_URL` | public | keepalive | Prod project URL for the anti-pause ping |
| `DISPATCH_URL` | public | notify | `…/functions/v1/dispatch-messages` endpoint, POSTed hourly by the **backup** workflow. The primary per-minute tick is pg_cron, which reads the same URL from Vault as `dispatch_messages_url` (§4a) |
| `PR_CONFLICT_PAGE_TO` | public, optional — **not set on this repo** | pr-conflict-monitor | Logins or `org/team`, comma-separated, paged on a conflict. Listed here because the monitor reads it, not because it exists: unset ⇒ the PR's author when that is a person, else a person who owns the repo, which on this user-owned repo reaches the owner. Set it only to page someone else |

### 3g. Local-dev / inactive (listed for completeness — not provisioned)
| Variable | Where | Status |
|---|---|---|
| `CI` | GitHub runner (auto) | toggles Playwright behavior; not user-set |
| `OPENAI_API_KEY` | `config.toml` (local Studio) | inert for the app — Supabase Studio's own assistant only |
| `SUPABASE_AUTH_SMS_TWILIO_AUTH_TOKEN` | `config.toml` template | **disabled** (SMS auth off) |
| `SUPABASE_AUTH_EXTERNAL_APPLE_SECRET` | `config.toml` template | **disabled** (Apple OAuth off) |
| `S3_ACCESS_KEY` / `S3_SECRET_KEY` / `S3_HOST` / `S3_REGION` | `config.toml` template | **disabled** (experimental OrioleDB storage unused) |

### One value, two names (don't double-count)
- `VITE_SUPABASE_URL` = `SUPABASE_URL` (platform + `GH var`)
- `VITE_SUPABASE_ANON_KEY` = `SUPABASE_ANON_KEY` (platform + `GH secret`)
- `VITE_VAPID_PUBLIC_KEY` = `VAPID_PUBLIC_KEY` (public half of the VAPID trio)
- `DISPATCH_SECRET` is the **one** value that must be set **identically** in two stores (`Supabase secret` + `GH secret`)
- `BACKUP_DATABASE_URL` is one secret used by two jobs (backup reads, deploy's migrate writes)

### The true secrets (rotate immediately if exposed)
`ANTHROPIC_API_KEY` · `SUPABASE_SERVICE_ROLE_KEY` · `VAPID_PRIVATE_KEY` · `DISPATCH_SECRET` ·
`AI_SPEND_ALERT_WEBHOOK_URL` · `BACKUP_DATABASE_URL` · `BACKUP_GPG_PASSPHRASE` ·
`SUPABASE_ACCESS_TOKEN`. Everything else is public/config by design.

---

## 4. Automated processes

### 4a. Scheduled jobs (two schedulers — `pg_cron` in Postgres, plus GitHub Actions cron; both UTC)

**`pg_cron` + `pg_net` — the dispatch tick (primary).** Both dispatchers are POSTed from inside
Postgres every minute:

| Job (`cron.job` name) | When (UTC) | Does | Vault secret **names** it reads |
|---|---|---|---|
| `dispatch-messages` | `* * * * *` | POSTs the `dispatch-messages` function; it picks who's due (local morning/evening, quiet-hours), generates the plan/recap and pushes | `dispatch_messages_url` + `dispatch_secret` |
| `dispatch-reminders` | `* * * * *` | POSTs the `dispatch-reminders` function; the per-task reminder sweep | `dispatch_reminders_url` + `dispatch_secret` |
| `purge-cron-run-history` | `17 3 * * *` | Deletes `cron.job_run_details` rows older than 7 days. pg_cron keeps a row per run forever otherwise — the two minute-jobs grew it to 1.5 GB and got prod restricted (2026-12-16) | none |

Each dispatch job reads its URL and the shared secret out of `vault.decrypted_secrets` **by name** (values
live only in Vault, never here), and a `where … is not null` guard makes the job a **no-op** until
the owner has created both — so local and fresh stacks stay quiet. Per-minute is cheap: the function
only sends inside a user's local send-window and `claim_message` dedupes per (user, local date,
kind), so almost every tick is a no-op with no push and no model call.

Owning migrations — `cron.schedule` upserts by job name, so re-running any of them is safe:

| Migration | What it does |
|---|---|
| `20260709033335_task_reminders_pipeline.sql` | schedules `dispatch-reminders` |
| `20260709140000_dispatch_messages_pg_cron.sql` | moves the proactive digest onto pg_cron — GitHub's scheduled workflows silently drop most ticks under load, and a dropped tick lost a user's push for the whole day |
| `20260714000000_dispatch_cron_pgnet_timeout.sql` | re-schedules **both** jobs with `timeout_milliseconds := 30000`; pg_net's 5s default timed out on the ~9s inline plan generation and raised false cron-health alarms |
| `20261216190000_cron_run_history_retention.sql` | schedules `purge-cron-run-history` — a 7-day bound on pg_cron's run log (`net._http_response` already self-purges via `pg_net.ttl`) |

Down path for any job: `select cron.unschedule('<job name>');`.

**GitHub Actions cron:**

| When (UTC) | Workflow | Does | Config it needs |
|---|---|---|---|
| `17 8 * * *` daily | `keepalive.yml` | One REST ping so the free Supabase project never pauses (401/403 = healthy) | `SUPABASE_URL` (var) + `SUPABASE_ANON_KEY` (secret) |
| `0 9 * * *` daily | `backup.yml` | Encrypted `pg_dump` of `public` → AES-256 GPG artifact (90-day retention) | `BACKUP_DATABASE_URL` + `BACKUP_GPG_PASSPHRASE` (secrets) |
| `0 * * * *` hourly | `notify.yml` | **Redundant backup only** (per its own header): POSTs the same `dispatch-messages` function the pg_cron tick drives. `claim_message` dedupes per (user, day, kind), so the pair can never double-send | `DISPATCH_URL` (var) + `DISPATCH_SECRET` (secret) |
| `7,27,47 * * * *` every 20 min | `pr-conflict-monitor.yml` | The repo's most frequent scheduled job. Labels a newly conflicted PR and pages a person at once (`--max-fix-requests 0` — nothing here answers a fix request), escalates one that stays conflicted, and clears stale labels | `PR_CONFLICT_PAGE_TO` (var, optional) |

Every scheduled job **preflight-skips green** until its config is set (an unconfigured repo is never
red). Scheduled workflows run only from `main`.

### 4b. Event-driven pipelines
| Workflow | Trigger | Does |
|---|---|---|
| `ci.yml` ("CI") | push to `main`, every PR, manual (`dependabot-merge.yml` starts it after a merge) | Secret-scan + forbidden-paths, Lint, Typecheck, Test (each is a required check); E2E smoke + Hooks-change guard (not required yet; the owner's branch-rule step adds them). Runs on `ubuntu-24.04`, never a moving `-latest` image (a moving image turned PRs red at an unchanged head in the kit) |
| `pr-union-check.yml` ("PR union check") | push to `main`, hourly, manual | Merges every open non-draft same-repo PR into a throwaway tree off `main`, runs the Python selftests plus lint, typecheck and unit tests, and on red names the PR whose addition broke the union. **Report-only**: it comments on that PR, never merges, pushes or labels, and is not a required check. **Manual (`workflow_dispatch`) only until the owner enables the push and hourly triggers** (the job runs every open branch's code, then saves a cache) |
| `deploy.yml` ("Deploy (prod)") | after green CI on `main` | `migrate` (applies pending migrations via `db push`) → `deploy-functions` (deploys Edge Functions) |
| Vercel (native Git integration) | push to `main` / any branch | Prod deploy on merge; preview deploy per branch. **Not** a GitHub Action |
| `dependabot-merge.yml` ("Dependabot merge") | after green CI on a `dependabot/npm_and_yarn/**` branch; manual (reports only) | Asks `scripts/check_dependabot_merge.py`. When every gate passes it squash-merges that exact commit and starts CI on `main`. It holds anything that is not Dependabot's own signed commits to `package.json` and `package-lock.json`, a breaking version, a new install script, or a check that is not green. Off switch: repository variable `DEPENDABOT_MERGE=off`. ADR 2026-12-23 |
| `pr-conflict-monitor.yml` ("PR conflict monitor") | push to `main`, every 20 min, manual | On a newly conflicted PR: labels it `conflict` and **pages a person at once** — this repo runs with `--max-fix-requests 0` because nothing here answers a fix request (no waker serves this checkout, no dispatcher runs against it, and dependabot's branches have no worktree). Escalates one that stays conflicted, and clears stale labels. Never merges, pushes or rebases. A pass that could not tell is a failure, watched by `pipeline-failure-alert.yml` |

**Forbidden paths (the `ci.yml` step "Block forbidden paths").** It ignores case (the dispatcher's macOS filesystem does) and fails a branch that tracks
`planning/`, a real `.env` file, key material (`.pem`, `.key`) or a `cyrus-setup` or
`cyrus-teardown` script (`.sh`, `.ps1`, `.cmd`, `.bat`), in the root or any folder. The setup
scripts are there for a reason the filename hides: a dispatcher that finds one in a worktree's
root runs it on worktree creation, with its full environment and outside the sandbox, before
any session or hook exists. A hook cannot stop that, because it constrains a session and this
runs before one; CI is the only layer that reads a branch's contents whoever wrote them. The
kit's `docs/SECURITY.md` carries the full reasoning. The `.husky/pre-commit` hook applies the
same `planning/` and `.env` rule to a commit, and scans every staged path but a deletion, so a
renamed file is scanned too.

**Deploy notes**
- Edge Functions auto-deploy on merge. `deploy-functions` **derives the list from the tree** — it
  globs `supabase/functions/*/index.ts` (which naturally excludes `_shared`, a helper dir with no
  `index.ts`) and deploys each match, so **every** function ships automatically and none needs a
  manual `supabase functions deploy`. A post-deploy smoke then probes each discovered function and
  fails on 404 / no response / 5xx, so a function that didn't land can't pass green.
- Migrations: `supabase/migrations/*.sql`, applied to prod by the `migrate` job (idempotent
  `db push`). **No auto down-migrations** — rollback is a manual `-- down:` block via `psql` +
  removing the `schema_migrations` row; data-lossy changes restore from a backup. `vercel rollback`
  reverts the frontend independently.
- AI panels CORS-block on Vercel **preview** URLs by design (`ALLOWED_ORIGIN` locks to the single
  prod origin) so previews can't spend the Anthropic budget.

---

## 5. Cost & billing posture (quick)

| Service | Can it bill you? | Guardrail |
|---|---|---|
| **Anthropic** | **Yes — the only one** | In-app **$20/mo global kill-switch** + **$10/mo per-user** sub-cap + per-call clamp + rate limits (`_shared/guardrails.ts`). Console email alerts at $10/$15 are the backstop |
| Supabase | No (Free pauses/read-only at limits) | keep-alive cron prevents the ~7-day inactivity pause |
| Vercel | No (Hobby pauses at limits) | confirm default usage emails are on |
| GitHub / npm / JSR / Docker / Web Push | No | free tiers / no account |

---

## 6. "Where do I change X?" quick reference

| To change… | Go to |
|---|---|
| A frontend/public var (`VITE_*`) | Vercel env (prod) + your `.env.local` (local) |
| A server secret (Anthropic key, VAPID, dispatch, owner id, webhook) | `supabase secrets set …` on the prod project |
| A CI/backup/deploy secret or variable | GitHub → Settings → Secrets and variables → Actions |
| AI budget caps / rate limits / models | **live knobs** — Admin panel → Guardrails (`app_config` via the `set_config` action; models are allowlisted per feature). No deploy. Fallback defaults live in `_shared/guardrails-constants.ts`; the $0.20 per-call ceiling stays a fixed rail hardcoded in TS + two SQL migrations — change all if ever touched |
| Auth policy (signups off, email confirm, redirect URLs) | Supabase → Authentication |
| Security response headers / CSP | `vercel.json` |
| Who is "owner" | `OWNER_USER_ID` (Supabase secret) — the gate for `generate-invite` + `admin`. The frontend reveals the owner UI via the `admin` `whoami` action, so no owner id ships to the client |

---

## 7. Files ported from the kit

These files came from `claude-project-kit`. `/sync-kit` does not read this table: it decides
what changed upstream by comparing a file's bytes with the kit's history. A byte-identical
file reads as *upstream-newer* when the kit moves; an adapted one reads as *drifted*, and a
person decides. This table says which is which, so a sync report can be read.

| File | Ported in | Kept as | Notes |
|---|---|---|---|
| `scripts/pr_conflict.py` | TOD-125 | **byte-identical** to the kit | The monitor half runs here; the waker half serves no checkout in this repo. Its whole selftest runs in CI, with one case stubbed: case 23 compares the role-account marker against the kit's bounce driver, which this repo does not vendor |
| `.github/workflows/pr-conflict-monitor.yml` | TOD-125 | the kit's job, **this repo's header** | Only the header comment differs |
| `.claude/hooks/stop-pr-check.py` | #59, 2026-07-03 | **adapted** | Predates TOD-122 by two months; #430 only recorded it here. Matched no kit revision checked on 2026-09-17 |
| `.claude/skills/fix-ci/SKILL.md` | #430 (TOD-122) | **adapted** | Matched no kit revision checked on 2026-09-17 |
| `docs/SESSION-BRIEF.md` | KIT-232 | **the kit's brief**, one word changed | Taken from the kit at bbe2000; "the kit ships" reads "this repo ships" for `/fix-ci` |
| `scripts/gh_fallback.py`, `scripts/check_pr_base.py`, `.github/workflows/pr-base.yml` | KIT-232 | **byte-identical** to the kit at bbe2000 | The PR-base gate is not a required check, as in the kit. Its comments name a PreToolUse stacked-branch guard, `docs/SECURITY.md` and a template twin this repo lacks; the brief names `scripts/scratch_run.py`, which a later bundle adds |

| `scripts/check_pr_union.py`, `scripts/scratch_run.py`, `scripts/pin_hooks_path.py` | TOD-120/124 bundle | **byte-identical** to the kit at 616c595 | The union check, the one-run-folder helper every selftest uses, and the `core.hooksPath` pin that `npm install` runs after husky. Each has a `test:*` script and a CI step |
| `.github/workflows/pr-union-check.yml` | TOD-120/124 bundle | the kit's job, **this repo's battery** | Report-only, not required. It runs `npm ci`, lint, typecheck and the unit tests as one chain (the union tree has no `node_modules`) and leaves out `test:watch`, `test:e2e` and `test:e2e:golden` |
| `docs/PIPELINE-CONTRACT.md`, `docs/TICKET-TEMPLATE.md`, `schemas/*`, `delivery.example.json` | TOD-126 | **byte-identical** to the kit at 616c595 | `schemas/` holds every schema the copied scripts read. This repo's `delivery.json` still validates against the kit's validator with 0 errors and the one `meta` label warning |
| `scripts/check_delivery_config.py`, `check_auto_approve.py`, `check_auto_merge.py`, `check_weekly_review.py`, `jsonschema_mini.py`, `telemetry_block.py`, `telemetry_scrape.py` | the kit-copies ticket | **byte-identical** to the kit at 616c595 | Their selftests run in CI as before |
| `scripts/check_schemas.py`, `scripts/telemetry_dashboard.py`, `scripts/check_ticket_dor.py` | TOD-126 / the kit-copies ticket | the kit's file, **small local changes** | `check_ticket_dor.py` keeps this repo's own checkbox-style out-of-scope regression case. | `check_schemas.py` skips the kit's own `validator-settings.example.json` and `pipeline-parts.json` when this repo has none. The dashboard selftest falls back to the `/work` template row when `.claude/skills/work` is absent (skills are user-level here). Both are listed `intentional` in `.claude/kit-sync.json`, and both belong in the kit |
| `templates/workflows/pipeline-*.yml` | the kit-copies ticket | the kit's, **`pipeline-review.yml` keeps this repo's `chance` gate** | The CI check that a staged workflow's scripts exist now ignores a script named only in a comment; the kit's templates name its own checkers there |
| `.husky/pre-commit` | TOD-124 | the kit's `--diff-filter=d -z` list, this repo's layout | A renamed or type-changed file is scanned now. Proven in a scratch clone with the KIT-151 test plan (blocked), and a deletion-only commit still commits |
| `e2e/acceptance/**`, `scripts/build-acceptance.mjs` | TOD-145 | **this repo's own** | The acceptance check's fake backend, its proof (`npm run test:acceptance`, in the E2E job) and the build. They are grader paths and risk paths: a session cannot change what the check sees in the pull request the check judges |

`.claude/kit-sync.json` names the kit's git URL and lists what is `intentional` here, so the
next `/sync-kit` stays quiet where it should.

Not a complete list: other `scripts/` and `.claude/hooks/` files are kit-derived too and are
not yet recorded here (no ticket yet).

---

## Keeping this current

Update this file whenever you **add or remove a service, an account, or an env var/secret** — same
PR as the change. Keep it table-first and value-free; push any new prose/runbook detail into
[`SERVICES.md`](SERVICES.md) and link to it. If a row here ever contradicts SERVICES.md, one of them
is stale — reconcile both.
