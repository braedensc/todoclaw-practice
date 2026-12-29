# Collaboration & Multi-Agent Workflow

How multiple people — and multiple Claude Code sessions — work on TodoClaw at the
same time without stepping on each other.

**Key mental model:** Claude Code does **not** coordinate across machines. Each
session is isolated and has no idea other humans or agents exist. Coordination is
**git + written context**, not a shared "Claude brain." The conflicts you'd hit
are the same two humans would hit — we just hit them faster, so the discipline
below matters more.

Most of this is **automatic** in this repo (see [Enforcement](#whats-automatic-enforcement)).
You rarely run these commands by hand — they're documented so the rules are legible.

---

## The one rule

**One task = one branch = one PR.** Never have two sessions editing the same
working directory at once. Keep branches small and short-lived: a branch that
lives 3 hours merges cleanly; one that lives 3 days collides.

---

## Branch naming

`<type>/<short-kebab-desc>` — `type` matches our conventional-commit prefixes:

| type | use for | example |
|---|---|---|
| `feat` | new feature | `feat/grid-drag` |
| `fix` | bug fix | `fix/cluster-overlap` |
| `chore` | tooling, deps, config | `chore/bump-vite` |
| `refactor` | no behavior change | `refactor/scoring-lib` |
| `docs` | docs only | `docs/collaboration` |

When the work has a Linear ticket, put its id in the branch —
`<type>/tod-nn-<short-desc>`, e.g. `feat/tod-12-admin-knobs`. See
[Task tracking](#task-tracking--who-works-on-what) for why that id earns its place.

---

## Starting new work (the routine)

Claude does this automatically; here it is explicitly:

```bash
git checkout main
git pull --ff-only                       # start from latest (skip if offline / no remote yet)
git checkout -b feat/<short-desc>
# ...work...  commit on the branch
gh pr create --fill                      # open a PR; CI + review is the merge gate
```

If `gh` fails (`x509: OSStatus -26276`, or a bogus *"The token in GH_TOKEN is
invalid"*), that is the sandbox TLS bug, not your credential — use `python3
scripts/gh_fallback.py pr-create …` instead, and see CLAUDE.md's **When `gh`
fails**.

You never merge your own work straight to `main` — that's what the PR + branch
protection is for.

---

## Running several Claudes at once — git worktrees

A **worktree** is a second checkout of the same repo in a different folder, on its
own branch. This is the current best practice for one person running multiple
parallel agents without them clobbering each other's files.

```bash
git worktree add ../todoclaw-grid feat/grid-drag      # new folder + new branch
git worktree add ../todoclaw-ai   feat/ai-panel
# Open a separate Claude Code session in each folder. Fully isolated:
# separate files, separate branch, separate context.

git worktree list                                     # see them all
git worktree remove ../todoclaw-grid                  # clean up when merged
```

Why worktrees beat just `git checkout` switching: switching branches mutates the
**one** working directory, so two sessions in the same folder fight. Worktrees
give each session its own folder. (Claude Code can also create/enter worktrees
for you — ask it to "work on X in a new worktree.")

**Where they land:** the `git worktree add` lines above put them *beside* the repo
(`../todoclaw-grid`); Claude Code's own worktree tool puts them *inside* it, under
`.claude/worktrees/<name>/`. Both work, but the nested ones are a second full copy
of the repo sitting in the tree that `npm run lint` walks — so `eslint.config.js`
ignores `.claude/worktrees/` (and `.prettierignore` matches it). Without that the
extra `tsconfig.json` roots make typescript-eslint's `tsconfigRootDir` inference
ambiguous and *every* file in the repo becomes a fatal parse error, which reads as
thousands of lint failures that have nothing to do with your change. If you add a
tool that walks the repo tree, exclude that directory in it too.

**Caveat:** `node_modules/` and `.env.local` are per-folder (both gitignored),
even though every worktree shares the *same* local Supabase stack — one
`project_id` (`supabase/config.toml`), one Docker stack, one Postgres DB. Each
new worktree needs:

```bash
npm install
scripts/dev-worktree-login.sh <slug>   # e.g. the worktree/branch name
```

The script writes that worktree's `.env.local` from the running local stack and
creates a dedicated `<slug>@todoclaw.local` login — so parallel sessions each get
their own account instead of sharing (and clobbering) one. Requires `supabase
start` already running; see [SETUP.md](SETUP.md#local-supabase). (The pre-commit
secret scan is the exception to the per-folder rule — it falls back to the main
checkout's `secretlint` via the shared git dir, so commits from a worktree are
still scanned even before you `npm install` there.)

---

## Never stack a PR

Every branch is cut from the base branch (`main`) and merges back into it. Never branch off
another feature branch, never merge two feature branches into each other, never base a PR on
one. Squash-merging a base rewrites `main`, so every PR stacked on it turns CONFLICTING at
once, and GitHub runs no checks on a conflicted PR, so they read as "no checks reported".
Bringing `main` *into* your branch (`git fetch origin main && git merge origin/main`) is fine.

Where this is caught here: the **PR base** workflow turns a PR based on a non-base branch red
(not a required check), and `scripts/gh_fallback.py pr-create --base` refuses such a base.
This repo's hook suite has no stacked-branch guard yet, so the first two are the whole net.

## Avoiding conflicts (the checklist)

- **Split work by feature folder, not by line.** Our `src/features/` layout (one
  folder per system: `grid/`, `list/`, `clustering/`, `ai/`, …) is built for
  this. Assign person A to `grid/`, person B to `ai/` — they almost never touch
  the same files. This is the single biggest conflict-avoider.
- **Small PRs, merged often.** Don't let a branch drift for days behind `main`.
- **Rebase on main before opening/updating a PR** if main moved:
  `git fetch origin && git rebase origin/main`.
- **`CLAUDE.md` + feature READMEs are shared coordination, not just docs.** Since
  each Claude session is isolated, written context is the *only* thing keeping
  separate sessions consistent (same scoring formulas, naming, conventions). Keep
  them current — update docs in the same PR as the code.
- **Committed hooks + CI mean every contributor's Claude plays by the same rules**
  (can't commit a secret, can't push to main) even if they never read this file.

### The one real danger zone: Supabase migrations

Two branches generating `supabase/migrations/` files in parallel will collide on
ordering/timestamps. **Serialize schema changes:**

1. Pull latest `main` *immediately* before `supabase migration new <name>` so your
   file sorts last.
2. Don't run two migration-producing branches at once without coordinating.
3. Get migration PRs reviewed and merged quickly — don't let them sit.

### Parallel-session protocol (learned the hard way, Stage 5 ∥ Stage 6)

Running several Claude sessions at once works well **if** the shared serialized
resources are handled explicitly. The Stage 5/6 parallel build collided three times
on ADR numbering and twice on doc-tail merges before these rules existed:

1. **Surface contracts in every kickoff prompt.** Each session gets an explicit
   "you own these paths; read-only everywhere else" list (feature folders, workflow
   files, specific docs). Code never collided under this rule — only shared docs did.
2. **Structurally eliminate shared counters.** ADRs are now one-file-per-decision
   with date+slug names (see `docs/ARCHITECTURE.md`) — no number to claim, no common
   tail to conflict. Prefer this shape for any future append-only log.
3. **The serialized-resources list** — these cannot be parallelized; ask Braeden to
   sequence: **DB migrations** (timestamp ordering), **golden E2E runs** (one shared
   test user + port 5174), **near-simultaneous merges to main** (deploy pipeline
   serializes itself, but doc-tail conflicts don't).
4. **Before claiming anything ordered** (a migration slot, a numbered artifact),
   check `origin/main` **and every open PR's diff** (`gh pr diff <n>`) — parallel
   sessions claim resources before they merge.
5. **The later-opened PR rebases.** Merge small and fast; the collision window is
   exactly the open-PR window.

---

## Task tracking — who works on what

Claude doesn't need a tracker; **humans do**, to claim a unit of work so two
sessions don't grab the same task. This project uses **Linear**
(`linear.app/todoclaw`, team `TOD`), reachable from a session over its MCP server —
so Claude reads the ticket itself rather than being told what it says.

The board *is* the roadmap: one project per phase, plus the cross-cutting Admin
control plane and Launch-readiness epics and a standing **Maintenance & polish**
queue. Sizing lives in Linear's native `estimate` field (2/3/4 = S/M/L) and the
work track in a `track:*` label.

**Status is the claim.** With one maintainer there's no assignee ceremony — moving
a ticket out of `Backlog` is what claims it:

| Status | Meaning | Who sets it |
|---|---|---|
| `Backlog` | Exists, not scheduled | the default |
| `Todo` | Claimed — this is next | Braeden |
| `In Progress` | A branch or draft PR exists | GitHub integration † |
| `In AI Review` | PR open, Braeden's court | GitHub integration † |
| `Done` | Merged | GitHub integration † |

† Once Linear's GitHub integration is connected (workspace Settings → Integrations),
those three transitions fire off branch and PR events and nobody sets them by hand —
git becomes the thing that writes board state, which is the only version of this that
doesn't drift. Until then they are manual, and the board is only as current as the
last person who remembered.

**Claiming convention:** move the ticket to *Todo*, then start a session with
"implement TOD-nn". The session reads the ticket over MCP, branches
`<type>/tod-nn-<short-desc>` (e.g. `feat/tod-12-admin-knobs`), builds, and opens the
PR; you review and merge. That branch form is doing two jobs at once — it satisfies
the PreToolUse branch-name guard *and* is what Linear's GitHub integration
autolinks on, which is what moves the ticket's status without anyone touching the
board.

**CI-green is deliberately not a board state.** The Stop hook blocks ending a turn
on a red PR (for a bounded number of attempts — see "What's automatic" below) and
branch protection blocks merging one, so "merged" already implies "green" — modelling
it in Linear too would only add a second thing to keep in sync.

Two things worth knowing when a session reads a ticket:

- A description that opens with a **Source note (board audit 2026-08-22)** block has
  been checked against `main`; one without it has not.
- Cited line numbers drift as the code moves. Trust file and symbol names over line
  numbers, and trust the repo over the ticket — a ticket is a plan, not a spec.

**Maintenance work is a queue, not a changelog.** File a ticket only for something
you found and consciously deferred; a bug you fix in the same session needs no
ticket, because git history already records it. Don't backfill tickets for merged
work.

---

## Binding a session to a ticket — local dispatch

The claiming convention above ("start a session with *implement TOD-nn*") still
works and needs nothing set up. This section is the other path: the delivery
pipeline's `/work` skill, which refuses to run on trust.

Since #392 this repo has a committed `delivery.json`, so the pipeline counts as
**configured**. Per `docs/PIPELINE-CONTRACT.md` §2 that makes a `ticket`-mode
session with no **pin** the *Broken* state, and broken fails closed — `/work`
stops before doing anything. The pin is one piece of authority a session cannot
write for itself: a **pin-writing** dispatcher — tier 0 below, or the
`github-actions` backend — places it **outside every worktree**, before the
session starts, and it carries the ticket's acceptance criteria and scope fence.

Not every dispatcher writes one. This repo's backend is `local-daemon`, and Cyrus
binds a session by **a named person delegating the ticket in Linear** — no file at
all, which satisfies the same doctrine by a different route
([ADR 2026-09-06](adr/2026-09-06-delegation-bound-dispatch.md)). Either way the
rule is unchanged: everything a session *can* write — the branch name, the PR
body — is reporting, never authority.

`scripts/pipeline_dispatch_local.py` is the human-run dispatcher (kit Tier 0). It
writes exactly the pin the CI dispatcher would, so a local `/work` run is properly
bound without standing up the whole GitHub Actions dispatch surface.

```bash
python3 scripts/pipeline_dispatch_local.py TOD-90     # bind this worktree
python3 scripts/pipeline_dispatch_local.py --show     # what is bound here?
python3 scripts/pipeline_dispatch_local.py --release  # tear the pin down
```

It reads the ticket from Linear using the key in `$LINEAR_API_KEY` (never passed
as a flag), or offline from `--ticket-file <issue.json>`. `--dry-run` prints the
pin without writing it. The pin expires in hours, so a stale binding stops
mattering on its own; `--release` when the session ends regardless — **you are the
dispatcher here**, so teardown is yours too.

Three properties are load-bearing, and each one refuses rather than guesses:

- **It is a human tool. An agent must never run it for itself.** A session that can
  place its own binding can retarget itself at another ticket, widen its own scope
  fence, or grant itself a budget nobody approved — the exact attack §3 exists to
  prevent. It detects a Claude Code environment and refuses, with no override flag.
  That check is *tamper-evident, not tamper-proof*: it names what it saw so a
  bypass is visible.
- **It will not invent acceptance criteria.** A missing or empty
  `## Acceptance criteria` section exits non-zero and writes nothing. The criteria
  are the grader for the run, and criteria written by the thing being graded are
  not a definition of done — an empty list is a Definition-of-Ready failure for a
  person to fix on the ticket. `python3 scripts/check_ticket_dor.py <ticket.json>`
  reports what else is missing.
- **It reads `delivery.json` from the committed copy on the default branch**, never
  the working tree. `dispatch.pinsRoot` decides where "the only authority" is read
  from, and a config a session can rewrite is a pin a session can plant.

`scripts/check_ticket_dor.py` and `docs/TICKET-TEMPLATE.md` come with it: the
dispatcher imports the gate's own parser instead of reading descriptions its own
way, so the criteria that land on a pin are the ones a human actually wrote. All
three files, like `schemas/` and `docs/PIPELINE-CONTRACT.md`, are vendored
byte-identical from claude-project-kit — fix them upstream, then re-sync.

> **Not yet wired into CI:** `npm run test:local-dispatch` (56 cases) passes 50 here
> and fails 6, all in one drift check that asserts this script, a pin-aware
> `.claude/hooks/pre-tool-use.py` and `templates/workflows/pipeline-dispatch.yml`
> still derive the pin key identically. This repo has neither of those two
> counterparties yet, so those cases fail on absent files, not on real drift. The
> parser half (`npm run test:dor`, 45 cases) *is* in CI. Turn the dispatcher step on
> once the pin-aware hook lands.

---

## What's automatic (enforcement)

This repo enforces the workflow at four layers so you don't have to remember it —
mirroring the security model in `CLAUDE.md`:

1. **Claude Code PreToolUse hook** (`.claude/hooks/pre-tool-use.py`) — runs before
   every tool call, model **cannot** bypass it:
   - Blocks `Edit`/`Write`/`git commit` while on `main`/`master`, forcing a new
     task onto a branch before it starts. `CLAUDE.md` also tells Claude to
     branch *proactively* before it ever hits this block.
   - Blocks `Edit`/`Write`/`git commit` on any branch whose name doesn't match
     `<type>/<short-kebab-desc>` — catches a new worktree session that starts
     work without renaming its auto-generated `claude/<random-codename>` branch
     (this landed unrenamed in a real PR, #55, before this guard existed).
   - Blocks `git commit`/`git push` on a branch whose PR is already **merged**
     (checks `gh pr view <branch> --json state`) — a branch pushed after its PR
     merges is silently stranded, since GitHub stops syncing that PR's head and
     stops running CI on further pushes to it (learned the hard way 2026-07-03,
     PR #54). Fails open if `gh`/network is unavailable, so it never blocks on
     something it can't verify — which, as of TOD-116, we know means this guard
     is silently absent in a dispatched session, where `gh` fails every call on
     TLS. There, checking before a follow-up push is a manual step again.
   - Blocks `gh pr merge` outright, including `--auto` — **merging is Braeden's
     action only.** Claude opens a PR and stops there. (`--disable-auto` is
     exempted, since it only undoes an auto-merge, never causes one.) One kind
     of pull request merges without him, and without Claude: a green Dependabot
     update for npm, merged by `dependabot-merge.yml` after its gate passes
     (ADR 2026-12-23).
   - Blocks `gh pr review --approve` in every spelling that yields an APPROVE
     event — flag, shorthand cluster (`-ab`), the bare interactive form, the
     REST/GraphQL endpoints, and a hand-rolled `curl` at `api.github.com`.
     **Approving is Braeden's action only**, for the same reason merging is: an
     approval is a claim to the next reader that *somebody else* looked at the
     work. `main` requires 0 approving reviews today, so this is not a merge
     unlock — it stops a session's own PR from *reading as reviewed* to the
     person who then merges it by hand. `--comment` and `--request-changes`
     reviews stay allowed; neither manufactures a human signal.
   - Blocks applying or removing a **protected label** — `hooks-change`,
     `agent:*`, `blocked:*`, `provenance:*` — via any `gh` spelling that writes
     one. `hooks-change` is what turns the Hooks change guard green, so a
     session that can apply it acknowledges its own guard-machinery change; the
     `agent:*`/`blocked:*`/`provenance:*` sets are dispatcher-owned
     (`docs/PIPELINE-CONTRACT.md` §6). Reading labels, and labelling with
     anything outside the protected set, are untouched.
   - **Config anchor** — blocks writing a protected git ref (`git update-ref`,
     `git replace`, `git branch -f main`, a fetch refspec landing on
     `origin/main`), repointing `origin`, or mutating `.git/**`. Several guards
     deliberately read values from the **default branch** rather than the
     worktree — `delivery.json`, the merged-PR base, the changed-file set a
     review is judged against — and that only means something while the *ref*
     is not model-writable. `dispatch.pinsRoot` is read from that same committed
     copy, so moving the anchor is how a session would choose where its own pin
     is looked for. Reads (`git log`, `git diff origin/main...HEAD`) and a plain
     `git fetch` — the one honest writer of `origin/main` — stay allowed.
   - Blocks a session from invoking `scripts/pipeline_dispatch_local.py`, which
     writes the dispatcher **pin**. Binding a session is a human's action: a
     session that can place its own pin can retarget itself at another ticket or
     widen its own scope fence. Reading the script and `--selftest` stay allowed.
   - **Pipeline guards (since 2026-08-25)** — six guards from
     `docs/PIPELINE-CONTRACT.md`, active **only** because this repo has a
     `delivery.json`: `pin-binding`, `ticket-branch`, `scope-fence`,
     `lifecycle-label`, `self-approval`, `telemetry-required`. See
     "What changes now that the pipeline guards are live" below.
2. **Claude Code Stop hook** (`.claude/hooks/stop-pr-check.py`) — runs whenever
   Claude tries to end a turn, and blocks (with a reminder) when:
   - the current branch has pushed commits ahead of `origin/main` with **no PR**
     at all yet,
   - the branch's open PR is **DIRTY** (merge conflicts with `main`), or
   - the branch's open PR has **failing CI** (`statusCheckRollup` shows a
     failing conclusion — this is what CLAUDE.md's "watch CI to green" rule
     means in practice).

   "Ahead of" is measured against `origin/main`, not local `main`: you branch
   off the remote and rarely update the local ref, so measuring against local
   `main` false-nags a branch that has nothing new. And a check that is red
   **pending a human** — today only CI's "Hooks change guard", which waits on
   the `hooks-change` label — is exempt from the CI nag, because no code change
   clears it and the only self-clear would be the session applying its own
   acknowledgement label, which another guard forbids. Both TOD-118.

   **It points at `/fix-ci` rather than letting the session improvise.** A hook
   cannot make a model run a skill; it can only block and inject text, so naming
   the loop *is* the mechanism. `.claude/skills/fix-ci/SKILL.md` triages a conflict
   before touching code, reads each failing job's log, pushes the smallest fix and
   re-watches.

   **The two not-green reasons share ONE bounded budget per branch** (three
   attempts, `MAX_FIX_ATTEMPTS`, tracked in the gitignored `.claude/.stop-pr-nag/`).
   The per-commit dedup below stops a loop on an *unchanged* commit, but a session
   that keeps pushing fixes gets a new sha each time and was nagged forever — and
   some failures no session can clear (a change under `.github/workflows/`, which a
   dispatched session's credential deliberately cannot push; a rebase the sandbox
   refuses). After the bound the hook escalates **once**, loudly, demanding a written
   report, and then stops blocking while still printing a visible notice — because
   "could not do it" and "nothing to do" must never render alike. A PR observed with
   nothing red and no conflict clears the ledger, so a *later* failure gets its own
   three attempts; CI merely still running does not. A human-pending-only red neither
   spends the budget nor clears it. (Ported from the kit, PRs #92/#95.)

   Dedups per `(branch, reason, commit sha)` so it can't loop even if the
   harness doesn't honor `stop_hook_active`, and fails open the same way as
   the PreToolUse hook above — including when `gh` cannot verify TLS, which is
   exactly the state inside a dispatcher's sandbox (TOD-116).
3. **Git pre-commit hook** (`.husky/pre-commit`) — blocks human/CLI commits on
   `main`. Bypassable with `--no-verify`, but…
4. **CI + branch protection** — the unbypassable gate. All changes land via PR
   with passing checks; no direct or force-push to `main`.

So in practice: just start working. If you (or Claude) try to edit on `main`, push
to an already-merged branch, or wrap up with no PR or red CI, you'll be told to
fix it first — that's the system doing its job, not an error. Merging itself stays
entirely yours: the PreToolUse hook only intercepts Claude's own tool calls, so it
blocks Claude from running `gh pr merge`, but never blocks you from merging via the
CLI or the GitHub UI.

### What changes now that the pipeline guards are live

`delivery.json` landed in #392, which by the contract's single discriminator made
this project **pipeline-configured** — but the hook contained none of the six
guards, so the config claimed an enforcement that did not exist. The first real
run (TOD-90) refused correctly *only* because `/work` checks the pin as part of
its own protocol: a well-behaved skill, not a binding guard. Any session that
skipped `/work` was unbound. That gap is now closed, and enforcement is on.

**For a human working here by hand, nothing changes.** No pin is present in an
ad-hoc session, and every guard that *withholds* something fails open for an
unpinned session. Ordinary edits, `npm test`, `git commit`, `gh pr create` and
even editing a CI workflow all behave exactly as before. This was verified
against this repo's real `delivery.json` before the change landed.

> **A Cyrus session is unpinned too, but it is not ad hoc.** Since the backend
> became `local-daemon`, the live lane binds by delegation and writes no pin. A
> guard that failed closed on pin absence would brick every ad-hoc session in this
> repo, so the lane is told apart another way: the dispatcher's OS account carries
> a root-owned **lane marker**, `/etc/claude-pipeline/dispatched-lane/<account>`, in
> folders root owns all the way down (KIT-241; written by card CK-10 of
> claude-project-kit's Stage E installer, as this repo has none; the older marker
> under the pins root still counts, but the role account can rename its folders).
> With it, the tracker guards apply as for a pinned `ticket` session — no direct
> ticket create, no protected label (`agent:*`, `blocked:*`, `provenance:*`,
> `hooks-change`, by name or by ID, nor defining or renaming one), no state set by
> name rather than its `linear.stateIds` ID, writes only to the ticket the worktree
> folder is named after, no rewrite of that ticket's acceptance criteria (a partial
> `patch` included). A marker the hook cannot check for counts as there, and with a
> marker no pin is read: none is written for that account, so one found there was
> forged. `scope-fence` and `ticket-branch` still do not hold on this lane. What
> holds besides is `self-approval` (unconditional), the hook's self-edit and
> config-anchor Bash arms, the protected-label guard, branch protection and CI —
> none of which read a pin. `~` in the pins root is the account's home from the
> account database, never `$HOME`, for the pin as for the marker; the hook's git
> reads run without the session's `GIT_*` variables or a global git config (a
> planted `GIT_DIR`, or a broken config at a planted `$HOME`, used to turn the
> pipeline off, KIT-240); and moving `delivery.json` out of the working tree leaves
> the pipeline on while a commit still holds it. Full table and the reasoning:
> [ADR 2026-09-06](adr/2026-09-06-delegation-bound-dispatch.md) and its KIT-241
> update; re-keying the binding is [KIT-18](https://linear.app/braedenclaw/issue/KIT-18).

**Two things change for everyone, pinned or not:**

- **Moving a ticket into `ready` is blocked.** Approving work is a human action
  and there is no in-session path to it — not even with `epic/*` provenance,
  which auto-approves only *out of session*. Ask for approval in a comment.
- **`delivery.json` must stay valid.** It is present, so it is a promise: if it
  becomes unparseable or its `version` is unrecognized, mutating tool calls fail
  closed until it is fixed. Editing `delivery.json` itself always stays allowed,
  so the repo can never be taken hostage by its own config.

**For a dispatched (pinned) session,** the branch must carry the ticket ID, writes
to `autonomy.riskPaths` are refused, the session cannot set or clear a protected
label (`agent:*`, `blocked:*`, `provenance:*`, `hooks-change`), set a state by name
rather than by its ID, or rewrite its own acceptance criteria, and it writes only to
its own ticket. An **expired** pin in ticket mode fails closed — a lapsed binding is
broken, not absent, or waiting would be an escape.

**If a pipeline guard blocks you and you think it is wrong,** read the reason: it
names the contract section and the fix. Do not work around it. The one guard that
is only half-enforced is `telemetry-required` — see `.claude/hooks/README.md`.

---

## Enterprise / large-scale notes

For when this grows beyond a couple of people:

- **Claude Code GitHub Action / `@claude` mentions** — tag `@claude` on an issue
  or PR; it runs in CI to implement or review, decoupled from anyone's laptop.
  Work happens in the cloud, reviewed through the normal PR flow. Biggest "team"
  unlock.
- **Cloud / remote agent sessions** — long-running tasks run server-side, so you
  can fan out many agents without tying up local machines.
- **Review is the bottleneck and the quality gate.** When agents write more code,
  human + automated *review* is what protects quality: required reviews,
  `CODEOWNERS`, and automated passes (we have `/code-review`).
- **Centralized governance** — org-wide settings, permission policies, audit logs
  (we already append `.claude/audit.log`), shared MCP/hook configs so every
  developer's agent is governed identically.
- **Architecture decides how well this parallelizes.** Clear module boundaries
  (our `features/` split) let many agents/people work with minimal merge surface.
  Tangled shared files are where parallel agentic work breaks down.

---

## Quick reference

```bash
# Start a task
git checkout main && git pull --ff-only && git checkout -b feat/<desc>

# Run parallel agents (one worktree per task)
git worktree add ../todoclaw-<task> feat/<desc>
git worktree list
git worktree remove ../todoclaw-<task>

# Keep up to date / resolve drift
git fetch origin && git rebase origin/main

# Bind this worktree to a ticket for /work, then tear it down (human-run)
python3 scripts/pipeline_dispatch_local.py TOD-nn
python3 scripts/pipeline_dispatch_local.py --release

# Finish
gh pr create --fill
```
