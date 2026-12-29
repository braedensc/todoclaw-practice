# ADR 2026-12-23 — A green Dependabot update for npm merges without a person

**Date:** 2026-12-23 · **Post-launch** (merge policy, supply chain) · **Status:** Accepted

Until now every merge into `main` was Braeden's click. Since #453 and #465 Dependabot opens
grouped npm updates each week: major versions skipped, a 7-day cooldown, the React packages in
one group. Braeden asked that the green ones merge without him. A session cannot do that, and
should not: the hooks block every form of merge. So GitHub has to, and three measured facts
decided how (2026-12-23):

- **`main` requires 4 of CI's 15 jobs.** GitHub's own auto-merge waits for the required checks
  only, so it would merge while the browser smoke test was still running, or red.
- **Auto-merge cannot be switched on once the required checks are green** ("clean status"), so
  it cannot be made to wait for the other eleven.
- **A merge made with a workflow's token starts no `push` run.** CI would not run on `main`, and
  `Deploy (prod)` waits for a green CI run on `main`.

## Decision

`.github/workflows/dependabot-merge.yml` runs when CI finishes green on a
`dependabot/npm_and_yarn/**` branch. It asks `scripts/check_dependabot_merge.py`, and when every
gate passes it merges that exact commit (squash, with the head commit pinned), then starts CI
on `main` through the `workflow_dispatch` trigger this change adds to `ci.yml`.

| Gate | What it requires |
|---|---|
| `open`, `author`, `branch` | An open pull request that Dependabot opened, from a branch of this repository, into `main` |
| `head` | Its head is still the commit CI passed on |
| `commits` | Every commit is Dependabot's own, with a signature GitHub verified |
| `files` | It changes `package.json` and `package-lock.json` at the root, nothing else |
| `manifest` | In `package.json` only the version ranges of existing dependencies change |
| `versions` | No range moves to a version semver calls breaking: a new major, or a new minor of a 0.x package |
| `lockfile` | No package gains an install script, and every new or changed package comes from the npm registry |
| `checks` | Every check on the head commit is green, and the four required ones plus the E2E smoke test passed for real, not by being skipped |
| `mergeable` | GitHub reports no conflict |

Everything else waits for a person: a breaking version, an update to GitHub Actions (it changes
workflow files), a pull request someone else has pushed to, a red check. A hold that will not
clear by itself is explained in one comment on the pull request.

**Sessions still never merge.** No hook changes. The `commits` gate is what keeps this path
closed to them: an author name can be typed by anyone, but only Dependabot's commits carry both
its name and GitHub's verified signature. A session that adds a commit to a Dependabot branch
takes that pull request out of this path.

**The gate cannot come from the pull request.** `workflow_run` reads the workflow and the script
from `main`. The job reads the pull request through the API as data and never checks out or
runs its code. The script only reads: its calls to GitHub are GETs, which its selftest pins. The
one merge call is in the workflow file. Branch protection still applies to it.

**To turn it off:** set the repository variable `DEPENDABOT_MERGE` to `off`, or disable the
workflow in the Actions tab. A failed run opens the "failing on main" issue
(`pipeline-failure-alert.yml`), since it has no pull request of its own to go red on.

## Not the pipeline's merge tier

`templates/workflows/pipeline-auto-merge.yml` (contract §11, still inert) is for pull requests a
session wrote, and by design never holds the merge: it asks for GitHub's auto-merge. This
workflow does call the merge endpoint. That is acceptable here and would not be there, because
the author is Dependabot and not a session, the gate reads only what a session cannot forge, and
the job runs `main`'s code alone.

## Alternatives rejected

- **GitHub's auto-merge, switched on when the pull request opens** (GitHub's documented recipe).
  Merges on 4 of 15 checks, and leaves `main` untested afterwards.
- **The same, after making every CI job required.** Fixes the first problem, not the second,
  and the workflow could not verify the setting. Requiring more of CI is still worth doing for
  a person's merges; it is a settings change of Braeden's.
- **A personal access token or app token, so that the merge starts `push` runs.** A long-lived
  write credential kept in GitHub, to save one `workflow_dispatch` call.

## What this does not defend against

- An update that passes all 15 jobs and is still wrong reaches production unattended: Vercel
  deploys `main` on every push. The cooldown, the skipped majors, the install-script rule and
  the smoke test narrow this; they do not close it. Security updates skip the cooldown.
- Someone with write access who forges check results. Branch protection assumes the same.
- A change to this workflow or its gate cannot be exercised from a branch. The selftest
  (`npm run test:dependabot-merge`) covers the decision, and a run started by hand with a pull
  request number reports the verdict and merges nothing.

**Unverified until the first merge:** that a CI run started by `workflow_dispatch` on `main`
triggers `Deploy (prod)` as a pushed one does. Watch the first one.
