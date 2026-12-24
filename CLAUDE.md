# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

---

## What This Is

TodoClaw is a standalone, multi-tenant-ready web app — a personal planner where tasks live on a free-canvas 2D grid (urgency × importance). The app is fully usable without AI; AI features are opt-in.

**TodoClaw is its own product.** Its own code, its `src/lib` Vitest suite, these docs, and product judgment are the **sole authority** for behavior, UX, and what "done" means — when something is wrong, fix it on TodoClaw's own merits, not by chasing legacy "parity." The scoring/clustering/collision constants (weights, thresholds, collision step) live in code and are pinned by `src/lib/*.test.ts`, which is the **oracle** for them.

> **Maintainer note:** TodoClaw originated from an earlier planner (EisenClaw). That origin story, the gitignored `planning/` reference files, and the `npm run legacy-ui` runner are maintainer-local and documented in `CLAUDE.local.md` (gitignored) — they aren't part of a fresh clone.

**If a dispatcher started this session — a ticket delegated you and nobody is watching —
read `docs/SESSION-BRIEF.md` first.** It is the committed, generic brief: your ticket is
your authority and the branch name is cosmetic; you run in a sandbox that allows writes only
in your worktree, behind a network allowlist, with a home you cannot read; the never-do list
(merge, approve, protected labels, moving tickets, editing guards); what the review stage
will do to your PR (a fresh reviewer, a possible re-prompt in your ticket's thread, a bounce
budget); and the runbook for the unexpected. Never try to ask a user who is not there —
comment on the ticket and ask for the blocked label instead. When your PR is red or
conflicted, the loop is **`/fix-ci`** (`.claude/skills/fix-ci/`), not an improvised one.

**A session the runner started** reaches the tracker only through its five `ticket` tools
(`read_ticket`, `comment`, `ask_question`, `file_finding`, `report_done`); the brief's §3 says
how. Facts of that sandbox, found by measurement:

- Its home is not writable, so put the npm cache in `$TMPDIR`: `npm ci --cache "$TMPDIR/npm-cache"`.
- Its Node is Homebrew's 23.x, while CI runs 22. A result that differs from CI is a version
  difference first.
- It has no working `gh` (TLS fails in the sandbox): open the PR with
  `python3 scripts/gh_fallback.py pr-create`, read checks with `pr-checks`.
- It has no Docker and no Deno, so `supabase start`, `supabase db reset` and the Deno job
  cannot run there. Say so in your last message; CI runs them.

---

## Stack

| Layer | Technology |
|---|---|
| Frontend | Vite + React 18 + TypeScript (strict) |
| Styling | Tailwind CSS (mobile-first) |
| Server state | TanStack Query — owns all tasks/habits: cache, loading, sync |
| UI state | React `useState`/`useContext` first; Zustand only if shared ephemeral state across distant components genuinely demands it |
| Backend | Supabase — PostgreSQL, Auth, RLS, Realtime, Edge Functions (Deno runtime) |
| Hosting | Vercel (frontend) + Supabase managed (backend) |
| AI | Anthropic API via Supabase Edge Functions — never called from the frontend |
| Testing | Vitest (unit/integration), React Testing Library (components), Playwright (E2E) |

**No Redux, ever.** Lightweight state only.

---

## Commands

> Real as of Stage 2 except `test:e2e` (Playwright, PR #5). Run `nvm use` (Node 22) first.

```bash
# Dev
npm run dev            # Vite dev server
supabase start         # Start local Supabase (Docker)

# Quality
npm run lint           # ESLint (flat config)
npm run format         # Prettier (write)
npm run format:check   # Prettier (check only — what CI runs)
npm run typecheck      # tsc -b (no emit)

# Test
npm test               # Vitest (unit + component, jsdom)
npm run test:e2e       # Playwright (added in Stage 2 PR #5)
npm run test:watch     # Vitest watch mode
npm run test:acceptance  # Build with dummy services, load it with the fake backend, check every screen (needs Chromium)
npm run test:union     # Union-check selftest (green alone, red together); also test:scratch-run and test:hooks-path
npm run device-lab     # Phone-matrix layout lab (local, needs `supabase start`) → device-lab-report/index.html

# DB
supabase migration new <name>    # New migration
supabase db reset                # Reset local DB + re-run migrations

# Deploy (CI does this on merge to main — don't run manually against prod)
vercel                 # Preview deploy
```

---

## Architecture

```
src/
  features/           # One folder per system; each has its own README.md
    grid/             # Free-canvas 2D grid, drag placement, quadrants (desktop-only since ADR-0028)
    list/             # Priority-ranked list view, sliders, inline edit
    clustering/       # Card clustering (seed-based, non-transitive)
    recurring/        # Recurring task logic and status computation
    habits/           # Daily habits + subtasks
    done/             # Done tab + permanent history log
    ai/               # Plan My Day + chat panel (opt-in, off by default)
  components/         # Shared UI primitives (no feature logic)
  hooks/              # Shared React hooks
  lib/                # Pure logic: scoring, dates, clustering math
  types/              # Shared TypeScript types (Zod schemas double as types)

supabase/
  migrations/         # Version-controlled schema; each file commented with intent + down path
  functions/          # Edge Functions (Deno); each has its own README.md

.claude/
  settings.json       # Claude Code hooks (committed, project-scoped)
  hooks/              # Hook scripts; see hooks/README.md
  audit.log           # Appended by PostToolUse hook (gitignored)

docs/                 # Human-facing cross-cutting docs (SETUP, SERVICES, ARCHITECTURE, STYLE)
planning/             # Reference only — gitignored, never published
```

**State ownership:** TanStack Query fetches/mutates tasks and habits via Supabase. Realtime subscriptions push updates; ignore echoed events from this client to avoid flicker. Drag state and cluster popups are local component state.

**Edge Functions run Deno, not Node.** Import style and testing differ. AI calls (Plan My Day, chat) happen server-side only — the Anthropic key is never in the frontend bundle.

---

## Conventions

**TypeScript:** strict mode. Zod schemas at boundaries (Edge Functions, forms); the inferred type IS the TS type — one source of truth.

**Files:** small and focused. Components do one thing. Logic lives in `lib/` or a feature's own module. Three similar files beat a premature abstraction.

**Naming:** kebab-case filenames, PascalCase components, camelCase everything else. Feature folders are named for the app's own features.

**Commits:** conventional commits — `feat:`, `fix:`, `chore:`, `refactor:`. No direct commits to `main`; all work via feature branches + PR. CI must pass before merge.

**PRs (all future work):** bodies must be scannable in under a minute — 2–3 plain sentences of what/why, one-line bullets for changes, one verification line. Everything deeper (rationale, edge cases, review writeups) goes in a `<details>` block, never the visible body. Target ≤ ~150 visible words.

**Docs (right-sized, post-launch):** fix any doc a change makes **stale** in the same PR — but don't expand docs proactively. A new ADR is warranted only for a decision that changes architecture, a security boundary, or an external service; routine features and fixes need none. (The bootstrap-era "ADR per PR" density was deliberate scaffolding and is retired — 2026-07-03.) Co-located READMEs for system-specific notes; `docs/` for cross-cutting concerns. New ADRs are one file per decision named `docs/adr/YYYY-MM-DD-slug.md` (no sequence number — avoids parallel-session collisions) and carry a `**Status:**` field (`Accepted`, or `Superseded by …` when a later ADR replaces it); full convention in docs/ARCHITECTURE.md's "How to add an ADR".

---

## Branch Workflow (do this automatically — never wait to be told)

Full workflow, worktrees, and team conventions: `docs/COLLABORATION.md`.

**At the start of any new feature, fix, or task — before your first `Edit`/`Write` — check the branch and create one if needed:**

```bash
git rev-parse --abbrev-ref HEAD          # what branch am I on?
# If on main (or the working tree has unrelated WIP), branch before editing:
git checkout main && git pull --ff-only  # start from latest (skip pull if offline/no remote)
git checkout -b <type>/<short-kebab-desc>
```

- **Branch name:** `<type>/<short-kebab-desc>`, type ∈ `feat | fix | chore | refactor | docs` — same set as commit prefixes. Examples: `feat/grid-drag`, `fix/cluster-overlap`, `docs/collaboration`. When the work has a Linear ticket, put the id in the branch: `<type>/tod-nn-<short-desc>` (e.g. `feat/tod-12-admin-knobs`) — that form still matches the guard, and it's what Linear's GitHub integration autolinks on to move the ticket's status. A new worktree session starts on an auto-generated `claude/<random-codename>` branch (e.g. `claude/cool-jones-ca5bef`) — rename it (`git branch -m <type>/<desc>`) before doing any work, don't let the codename land in a real PR.
- **One task = one branch = one PR.** Keep branches small and short-lived — they merge cleanly; long-lived branches collide.
- **The PreToolUse hook enforces this:** `Edit`/`Write`/`git commit` are *blocked* while on `main`, or on any branch whose name doesn't match `<type>/<short-kebab-desc>` (so an unrenamed `claude/<codename>` branch is blocked too). It also blocks `git commit`/`git push` on a branch whose PR is already merged (see below). If you see any of these blocks, it isn't a bug — branch fresh (or rename) and retry, do not try to work around it.
- **Don't switch branches mid-task** if files are uncommitted. Commit or stash first.
- **Migrations are serialized:** before adding a `supabase/migrations/` file, pull latest main so your timestamp/order is last. Never generate migrations on two branches in parallel without coordinating.
- **Open a PR when the task is done** (`gh pr create`); never merge your own work directly to `main`. **Merging is Braeden's action only — never run `gh pr merge` in any form, including `--auto`, and never enable auto-merge.** Opening the PR is the end of Claude's involvement. (The one merge that is not Braeden's is not Claude's either: a green Dependabot update for npm is merged by the `Dependabot merge` workflow, ADR 2026-12-23. A commit of yours on a Dependabot branch takes that pull request out of that path, so fix a Dependabot update on a branch of your own.) *(Also enforced by hooks: a Stop hook, `.claude/hooks/stop-pr-check.py`, blocks ending a turn on a pushed branch with no PR; a PreToolUse hook blocks `gh pr merge` outright. See docs/COLLABORATION.md's "What's automatic" section.)* *(If `gh` itself fails — including with **"The token in GH_TOKEN is invalid"**, which is **not** an invalid token — open the PR with `python3 scripts/gh_fallback.py pr-create --title "…" --body-file <file> --base main`. See **When `gh` fails** below.)*
- **After opening or updating a PR, watch CI to green before considering the task done:** `gh pr checks <n> --watch`. If a check fails, read the failing job's log (`gh run view <run-id> --job <job-id> --log`), fix it, push, and re-watch — don't hand a red PR back and call it finished. Running local checks (`npm test`/`typecheck`/`lint`) first is necessary but not sufficient — CI catches things local runs miss (e.g. `format:check`, which isn't part of `npm run lint`), so treat the PR's actual CI status as the source of truth, not your local run. *(Also enforced by the same Stop hook — it blocks ending a turn while the branch's open PR has a failing check.)* *(If `gh` fails — a **"The token in GH_TOKEN is invalid"** error is **not** an invalid token — read status with `python3 scripts/gh_fallback.py pr-checks <n>`. It has no `--watch`; it exits non-zero while any check is pending or failed, so re-run it to poll. See **When `gh` fails** below.)*
- **Before pushing a follow-up commit to an already-open PR, confirm it's still open** (`gh pr view <n> --json state`) — a PR can merge between your last check and your next push. A commit pushed to a merged PR's branch is silently orphaned: no CI runs, GitHub stops syncing the PR's head, and the content never reaches `main`. If it's merged, branch fresh off the new `main` instead. *(Also enforced deterministically by the PreToolUse hook — it blocks the commit/push outright once a branch's PR is MERGED, not just a written reminder.)* *(If `gh` fails — again, **"The token in GH_TOKEN is invalid"** is **not** an invalid token — you have no state read: the fallback ships three operations by design and this is not one of them, **and** the merged-PR hook itself shells out to `gh pr view` and fails open when that errors, so in that environment the automatic backstop is silently absent too. Don't push follow-ups blind. `git ls-remote --heads origin <branch>` still works (git honours `SSL_CERT_FILE`); an empty result means the branch is gone, which with delete-on-merge means merged. Otherwise branch fresh off updated `main`, or ask Braeden. See **When `gh` fails** below.)*
- **When `gh` fails, it is a TLS bug and not your token.** Inside the dispatcher's sandbox every `gh` call fails with `tls: failed to verify certificate: x509: OSStatus -26276`, and `gh auth status` reports **"The token in GH_TOKEN is invalid."** That message is a lie — the token is fine. Go on darwin ignores `SSL_CERT_FILE`/`CURL_CA_BUNDLE` and asks the macOS platform verifier instead, whose user and admin trust domains answer *"No keychain is available"* in there where outside they answer the benign *"No Trust Settings were found"* — two states that share an exit code and mean opposite things. Not fixable from configuration: the sandbox exposes filesystem and network controls only. `curl`, `git`, Python and Node all honour `SSL_CERT_FILE`, so everything that is not a Go binary keeps working. Use **`python3 scripts/gh_fallback.py`** — `pr-create`, `pr-checks`, `pr-comment`, plus `doctor` to print which path this environment will take. It tries `gh` first and reports `path: gh` or `path: rest` on every call, so neither a recovered `gh` nor a broken fallback can hide. **It has no merge operation and must never grow one, and `pr-create --base` refuses any base that is not `main`, `master` or the repository's default branch (never stack a PR):** its `ENDPOINTS` set is the only thing keeping a session-editable tool that holds the GitHub token off the merge endpoint, which is why `scripts/gh_fallback.py` sits behind the human-only `hooks-change` label in CI alongside the hooks. Cause and measurement: TOD-116, KIT-71/KIT-74.

---

## Hard Rules

These apply every session without exception:

1. **`planning/` is reference, never published.** It is gitignored. Never stage, commit, or push anything from it. Reading it to port logic is expected; copying its files is not.

2. **Secrets are never output.** Never echo, log, comment, or paste the value of any API key, token, password, or private key. Reference by name only (e.g. `process.env.ANTHROPIC_API_KEY`).

3. **No secret values in code.** If a secret value appears in any file about to be committed, block and flag it. Only `.env.example` (placeholder values) is committed.

4. **Supabase service role key is server-only.** It has admin DB access. It must never appear in any frontend file or client bundle.

5. **No direct or force push to `main`.** All changes via PR. CI is the unbypassable gate.

6. **The entire planner works without AI.** AI is additive, never required — a hard invariant. (MVP note, Stage 4: for the **invite-only** app on the owner's key, AI is available to every signed-in/trusted user; the original "opt-in, off by default" consent gate is **deferred** — see ADR-0014/0015. The owner key is bounded by server-side rate limits + a monthly budget kill-switch, not per-user consent. Re-adding a consent layer later is a thin change.)

---

## Security Model (three independent layers)

1. **Claude Code hooks** (`PreToolUse`) — guard Claude's real-time tool calls; the model cannot bypass these.
2. **Git pre-commit hooks** (Husky + secretlint) — guard commit contents locally (bypassable with `--no-verify`, but caught by CI).
3. **CI + branch protection** — the unbypassable gate on every PR. Same checks: secretlint, lint, types, tests.

At the database layer: **RLS on every table** (`user_id = auth.uid()`). No raw SQL — Supabase query builder only. Input validated with Zod at every boundary.

Two hard rules that RLS does **not** cover — each has a deterministic CI guard so a violation cannot merge unnoticed:

- **RLS is a *who* check, not a *how much* check.** Every user-writable table needs a **per-user row cap** (a `before insert` trigger that counts the caller's own rows and raises over a limit) **and a size `CHECK`** on any unbounded text/jsonb column. Without them, one user can storage-bomb a table or fold an unbounded blob into an LLM prompt. Enforced by the **volume-bound guard** (`scripts/check-write-caps.mjs`, CI job "Volume-bound coverage (static)"); a genuinely-bounded-by-other-means table goes in that script's reviewed allowlist with a one-line reason.
- **`revoke … from public` is not a fence — name the client roles.** It only removes a grant held
  *through* `PUBLIC`; it cannot remove an explicit per-role grant, and since postgres 17.6.1.165 the
  default ACL hands every new function in `public` an explicit `anon` + `authenticated` EXECUTE. So a
  server-only RPC must revoke from `anon, authenticated` **by name** (migration `20260827020000` reset
  the whole surface and revoked the default). The client-callable set is now an explicit list, enforced
  by the **client-execute-surface check** (check I in `scripts/check-rls-live.mjs`, CI job "RLS coverage
  (live DB)"): a new client RPC needs a `grant execute` **and** a `CLIENT_CALLABLE_FUNCTIONS` entry.
  See ADR 2026-08-27.

- **An invariant enforced only inside an RPC is bypassable.** If a cap or scoping rule lives only in a `SECURITY DEFINER` function, the underlying table still needs a **backstop** (a trigger/`CHECK`) or the **direct write grant must be revoked** so the RPC is the only path. And any `SECURITY DEFINER` function granted to `authenticated` **must scope its writes to `auth.uid()`** — a DEFINER function bypasses the RLS of the tables it writes (the weather_cache_put hole, #310). Enforced by the **DEFINER-scope guard** (`scripts/check-definer-grants.mjs`, CI job "DEFINER-scope coverage (static)"), which forces a human to classify every such function's scoping before it can merge.

---

## Key Design Decisions

- **Grid coords:** `x` = urgency (0–1 left→right), `y` = importance (0–1 bottom→top — y is inverted from screen coords). Split at 0.5 for quadrants.
- **Priority score:** `x×0.45 + y×0.55 + (daysUntil(due) ≤ 2 ? 0.18 : 0)` — importance weighted above urgency.
- **Due dates are wall-clock, never instants** (ADR 2026-07-08-due-dates-wall-clock): `tasks.due` is a floating `date` ('YYYY-MM-DD', the day the user picked) and `tasks.due_time` an optional local `time`, both interpreted in `user_schedule.timezone` (same authority as the daily reset). Project to a real instant ONLY via `dueInstant()` in `src/lib/dates.ts` (countdowns, reminder fire times); day-diff via `daysUntil` (client) / `daysUntilInTZ` (edge functions) — never `new Date('YYYY-MM-DD')`, which lands on the previous local day west of UTC.
- **Start dates / pause (2026-07-17):** `tasks.start_date` is a wall-clock date like `due`. While `start_date > today-in-user-tz` the task is **dormant**: excluded from all planning readers (run-plan, dispatch RPC, chat-context ACTIVE, client buildPlanRequest, `list_tasks` marks it `paused_until`), and its reminders are suppressed (`due_task_reminders` gate). Pause = set a future `start_date` (SchedulePanel "Pause", BabyClaw `pause_task`); resume = null. Pausing a NON-recurring task past its due date also **clears `due`/`due_time`** in the same write (`pauseClearsDue` in `src/lib/start-date.ts`; server twin inline in `pause_task`) — otherwise it wakes already weeks overdue; the DB trigger drops the orphaned reminders, and BabyClaw reports the clear and asks for a new due date (2026-08-18). On the render surfaces a dormant task leaves the ordinary flow — out of the staged tray, out of the list's ranked body, out of MobileMatrix's quadrants — and surfaces in the collapsed Paused strip (list + mobile overview) and the chat PAUSED block. The exception is a **placed** card: since #337/#338 it stays on BOTH grids in the slate paused dress and is fully DRAGGABLE (`dormantPlaced` in use-grid.ts) — do not re-add read-only guards. They self-wake (read-time predicate `isDormant` in `src/lib/start-date.ts` — no cron). **Any new task-reading surface must apply this predicate.**
- **Recurring: due-ness is derived; `nextDueOn` schedules an occurrence, `due` is only the reminder anchor (2026-07-29).** A recurring chore surfaces via `recurringStatus`, which reads **`recurring.nextDueOn` first** (a one-shot wall-clock day — "do laundry tomorrow") and falls back to the cadence clock (`frequencyDays - daysSince(lastDoneAt)`). Both branches produce the SAME labels/codes, so all ~11 readers honor an override with no changes of their own. The override is **consumed by the next completion** (`recurringCompletion` clears it, so the user's rhythm resumes from the real completion) and also **retires at read time** once a completion caught up with it — self-healing, no cron, like `isDormant`. `tasks.due`/`due_time` on a chore remain the **reminder occurrence anchor** (`next_recurring_fire_at` phases off them and never advances them), NOT a deadline; no board/plan reader consults them, and `duePhrase` must not report one as a deadline. The schedule editor's calendar writes both on a chore (`useSetDueWithDefaultReminder`) so the occurrence and its reminder land on one day. The cadence ladder lives in exactly **two** places — `src/lib/recurring.ts` and `_shared/recurring-status.ts` (the trees can't import from each other); never re-derive it a third time, and never branch on a status *label* (`daysLeft` is the number to test). A recurring completion sets neither `completed_at` nor the `daily_state.done` map, so **every surface that hides done tasks must also check `recurringDoneToday`** (grid `isPlaced`, MobileMatrix, ListView, `_shared/chat-context.ts`).
- **Ongoing session log (2026-07-28):** an ongoing project is chipped at, not finished, so its everyday ✓ means **"I worked on this today"** — it logs a session and **never archives** (no `completed_at`, no history row, no `daily_state` write, no move on the board; the card stays put and tapping ✓ again un-logs today). Finishing one is a separate, confirm-gated action. `tasks.worked_days` is a `date[]` of local wall-clock days (same floating model as `due`/`start_date`), newest-first, capped at `WORKED_DAYS_CAP` = 14 (DB CHECK `tasks_worked_days_len`); the only write path is the `log_task_work()` RPC. Derive every fact from `workRecency()` — `src/lib/worked.ts` (oracle) + its Deno twin `_shared/worked.ts` — never from the raw array. Pacing is ONE soft rule plus prompt prose: a project **worked today** is excluded from today's plan candidates, and one **worked yesterday** isn't big-rock eligible on a busy board. Nothing the model reads may carry verdict vocabulary ("resting", "due for a session") — raw facts only, or it degenerates into a mechanical every-N-days cadence. There is no per-project rhythm knob, and a long gap is normal use, never neglect: no copy may scold one. A logged session also counts as attention for `staleness()` (visual-urgency.ts), so a worked project never ices over.
- **Clustering:** seed-based, non-transitive. `CX=0.09, CY=0.07` overlap thresholds. A "bridge" card move cannot cascade-regroup distant clusters.
- **Collision resolution:** spiral outward from target, step `0.016`, clamp to `[0.04, 0.96]`. Only called on list-view slider commit — NOT on grid drag (overlap→cluster handles it there).
- **Daily reset:** computed against the user's stored timezone, not server UTC. The `user_schedule.timezone` column (hoisted out of `config` jsonb — see ADR-0007) is authoritative; `daily_state` is one row per `(user_id, local-date)`, so the reset is non-destructive (today = today's row).
- **Realtime conflict:** higher `_clientRev` (epoch ms) wins. Ignore Realtime events that originated from this client.
- **Mobile layout gate:** `(max-width: 719px), ((pointer: coarse) and (min-aspect-ratio: 8/5) and (max-width: 1023px))` — narrow viewports PLUS landscape phones (ADR 2026-07-23-phones-stay-mobile-in-landscape); iPads stay desktop in both orientations. The leg is aspect+width, NEVER height: the iOS keyboard shrinks the layout viewport in installed PWAs, so a height ceiling flips the shell mid-typing on a landscape iPad (and iPad tab chrome makes their viewports phone-short anyway). Lockstep homes pinned by use-is-mobile.test.ts: `MOBILE_MEDIA_QUERY`, the index.css locked-shell block, Tailwind's `wide` (the complement). Three lockstep homes: `MOBILE_MEDIA_QUERY` (`useIsMobile`), the index.css locked-shell block, and Tailwind's `wide` screen (the exact complement, spelled without `not()`). Mobile has no INLINE grid (ADR-0028): `MobileMatrix` is the everyday surface (grid-only mode's TouchGridSurface is the takeover exception), repositioning is the Move-to-quadrant sheet, adding is the bottom-nav ➕ sheet. **The gate decides layout ONLY** (ADR 2026-07-22-capability-keyed-insets-width-keyed-shell): safe-area insets are unconditional `env()` on body, touch ergonomics key on `(max-width: 719px), (pointer: coarse)`, and standalone JS logic keys on `navigator.standalone` — never `matchMedia('(display-mode: standalone)')`, which iOS 26 home-screen apps do NOT match.
- **Theme (dark mode, TOD-135):** the palette is `--c-*` RGB triplets in `src/index.css` (`:root` light, `html.dark` dark). The preference (`light | dark | system`) is **device-local** localStorage (`todoclaw.theme`), never account config, never sent to the server or AI. It applies before first paint through a classic same-origin script (the CSP is `script-src 'self'`, so no inline script). Three lockstep homes, pinned by `src/lib/theme-boot.test.ts`: `src/lib/theme.ts` (key, literals, `DEFAULT_THEME_PREFERENCE`), `public/theme-boot.js` (pre-paint copy, whose theme-color literals equal `--c-bg`), and the `index.html` tags (`<meta name="theme-color">` + `<script src="/theme-boot.js">` in `<head>` before the module entry). After boot, `useTheme()` (`src/hooks/use-theme.ts`, mounted in `App`) owns the state.
- **Drag/drop implementation:** spike @dnd-kit vs. raw pointer events before committing — the free-canvas model (continuous coords, custom clustering) cuts against @dnd-kit's sortable grain. Touch/mobile is the hard requirement.
- **History:** completion log (newest-first). Not append-only: `×` removes a completion record (owner-scoped `DELETE` on `history`, added 2026-07-05). Restore (↩) returns any completion whose task is still live to the grid — it clears today's `done` flag (the only thing hiding a task) so the task reappears at its stored x/y. Recurring tasks do NOT go to history — they reset `lastDoneAt`.

Full decision log with rationale: `docs/ARCHITECTURE.md`.
