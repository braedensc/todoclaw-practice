#!/usr/bin/env python3
"""The gate for the Dependabot merge workflow (ADR 2026-12-23).

`.github/workflows/dependabot-merge.yml` merges a Dependabot pull request for npm once
this script says that every condition holds. This file reads and decides. It never
merges, approves, labels, comments or starts a workflow: its only calls to GitHub are
GETs, and the selftest pins that. The one write, the merge, lives in the workflow, where
a reviewer sees it.

    find      print the open pull request whose head is a given branch and commit
    gather    read one pull request from GitHub with `gh` into a folder
    decide    judge that folder and print the verdict as JSON
    explain   turn a verdict into Markdown for the run summary or a comment
    --selftest

WHAT QUALIFIES. All of these, and nothing else:

    open        the pull request is open and not a draft
    author      Dependabot opened it
    branch      it comes from a branch of this repository and targets the default branch
    head        its head is still the commit CI passed on
    commits     every commit is Dependabot's, with a signature GitHub verified
    files       it changes package.json and package-lock.json at the root, nothing else
    manifest    in package.json only the version ranges of existing dependencies change
    versions    no range moves to a version semver calls breaking: a new major, or a
                new minor of a 0.x package
    lockfile    nothing new runs a script at install time, and every new or changed
                package comes from the npm registry
    checks      every check on the head commit finished green, and the named ones with
                a real pass, not a skip
    mergeable   GitHub reports no conflict

WHY THE COMMITS GATE IS THE ONE THAT MATTERS MOST. Anyone who can push to this repository
can push to a Dependabot branch, and a commit's author name is whatever its writer typed.
A signature GitHub verified is not: only Dependabot's own commits carry Dependabot as the
author AND that signature. So a session or a person who adds a commit to one of these
pull requests takes it out of this path, and it waits for a person like any other.

FAIL DIRECTION. Every uncertainty holds. Evidence that is missing or unreadable fails its
gate: "could not look" is never read as "nothing found" (docs/PIPELINE-CONTRACT.md §13).
A check that has not finished is reported as `pending`, so the caller can wait and ask
again, and is never read as green.

Stdlib only. Runs on Python 3.9 and later.
"""
import argparse
import copy
import json
import os
import re
import subprocess
import sys
import time

DEPENDABOT = "dependabot[bot]"
MANIFEST = "package.json"
LOCKFILE = "package-lock.json"
ALLOWED_FILES = (MANIFEST, LOCKFILE)
DEP_SECTIONS = ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")
REGISTRY = "https://registry.npmjs.org/"

# Checks that must report a real pass on the head commit. Each is a job name in
# .github/workflows/ci.yml, and the selftest fails if one is renamed there and not here.
# Every other check must still finish green; these may not be skipped as well.
MUST_PASS = ("Secret scan + forbidden paths", "Lint", "Typecheck", "Test", "E2E (smoke)")
ACTIONS_APP = "github-actions"
GREEN = ("success", "skipped", "neutral")

# What `judge` reads, and the file `gather` keeps each one in. One table, used for both
# the writing and the reading, so the two cannot drift apart. True marks JSON; the others
# are the files' own text, parsed by the gate that reads them.
EVIDENCE_FILES = (
    ("meta", "meta.json", True), ("pr", "pr.json", True), ("commits", "commits.json", True),
    ("files", "files.json", True), ("check_runs", "check_runs.json", True),
    ("statuses", "statuses.json", True),
    ("package_base", "package.base.json", False), ("package_head", "package.head.json", False),
    ("lock_base", "lock.base.json", False), ("lock_head", "lock.head.json", False),
)

# Gates about the pull request's own content. A hold on one of these will not clear by
# itself, so the workflow says so on the pull request. A red or unfinished check needs no
# comment: the checks list already shows it.
CONTENT_GATES = ("commits", "files", "manifest", "versions", "lockfile")

RANGE = re.compile(r"^(\^|~|)(\d+)\.(\d+)\.(\d+)$")
SHA = re.compile(r"^[0-9a-f]{40}$")
REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_ABSENT = object()


# ── deciding ────────────────────────────────────────────────────────────────────────────


def _compat_key(version):
    """What a caret range holds fixed: the first part of the version that is not zero."""
    major, minor, patch = version
    if major > 0:
        return (major,)
    if minor > 0:
        return (0, minor)
    return (0, 0, patch)


def _dotted(version):
    return ".".join(str(part) for part in version)


def judge_manifest(base_text, head_text):
    """Compare package.json at the merge base and at the head.

    Returns (manifest_ok, manifest_detail, versions_ok, versions_detail).
    """
    try:
        base = json.loads(base_text)
        head = json.loads(head_text)
    except (TypeError, ValueError):
        base = head = None
    if not isinstance(base, dict) or not isinstance(head, dict):
        return (False, "could not read package.json at the base or at the head",
                False, "could not compare the versions")

    problems = []
    for key in sorted(set(base) | set(head)):
        if key in DEP_SECTIONS:
            continue
        if base.get(key, _ABSENT) != head.get(key, _ABSENT):
            problems.append("`%s` changes" % key)
    changed = []
    for section in DEP_SECTIONS:
        old = base.get(section, {})
        new = head.get(section, {})
        if not isinstance(old, dict) or not isinstance(new, dict):
            problems.append("`%s` is not a table of names and versions" % section)
            continue
        for name in sorted(set(new) - set(old)):
            problems.append("%s gains %s" % (section, name))
        for name in sorted(set(old) - set(new)):
            problems.append("%s loses %s" % (section, name))
        for name in sorted(set(old) & set(new)):
            if old[name] != new[name]:
                changed.append((name, old[name], new[name]))

    if problems:
        manifest = (False, "package.json changes more than version ranges: " + "; ".join(problems))
    else:
        manifest = (True, "package.json changes only version ranges (%d of them)" % len(changed))

    breaking = []
    for name, old, new in changed:
        was = RANGE.match(old) if isinstance(old, str) else None
        now = RANGE.match(new) if isinstance(new, str) else None
        if not was or not now:
            breaking.append("%s: `%s` to `%s` is not a plain version range" % (name, old, new))
            continue
        if was.group(1) != now.group(1):
            breaking.append("%s: the range changes its shape, `%s` to `%s`" % (name, old, new))
            continue
        before = tuple(int(part) for part in was.groups()[1:])
        after = tuple(int(part) for part in now.groups()[1:])
        if after <= before:
            breaking.append("%s goes from %s to %s, which is not an upgrade"
                            % (name, _dotted(before), _dotted(after)))
        elif _compat_key(before) != _compat_key(after):
            breaking.append("%s goes from %s to %s, a breaking version by semver"
                            % (name, _dotted(before), _dotted(after)))
    if breaking:
        versions = (False, "; ".join(breaking))
    else:
        versions = (True, "no version moves past what a caret range allows")
    return manifest + versions


def judge_lockfile(base_text, head_text):
    """Compare package-lock.json at the merge base and at the head. Returns (ok, detail)."""
    try:
        base = json.loads(base_text)
        head = json.loads(head_text)
    except (TypeError, ValueError):
        base = head = None
    if not isinstance(base, dict) or not isinstance(head, dict):
        return False, "could not read package-lock.json at the base or at the head"
    old_packages = base.get("packages")
    new_packages = head.get("packages")
    if not isinstance(old_packages, dict) or not isinstance(new_packages, dict):
        return False, "package-lock.json has no `packages` table, so it cannot be compared"
    if base.get("lockfileVersion") != head.get("lockfileVersion"):
        return False, ("the lockfile format changes, %r to %r"
                       % (base.get("lockfileVersion"), head.get("lockfileVersion")))

    problems = []
    added = touched = 0
    for path in sorted(new_packages):
        entry = new_packages[path]
        if path == "":
            continue
        old = old_packages.get(path)
        if old == entry:
            continue
        name = path.split("node_modules/")[-1]
        if not isinstance(entry, dict):
            problems.append("%s is not a package entry" % name)
            continue
        touched += 1
        if old is None:
            added += 1
        ran_before = isinstance(old, dict) and bool(old.get("hasInstallScript"))
        if entry.get("hasInstallScript") and not ran_before:
            problems.append("%s runs a script at install time and did not before" % name)
        if entry.get("inBundle"):
            continue  # shipped inside its parent's own archive, which is checked below
        resolved = entry.get("resolved")
        if not isinstance(resolved, str) or not resolved.startswith(REGISTRY):
            problems.append("%s does not come from the npm registry" % name)
        elif not isinstance(entry.get("integrity"), str) or not entry["integrity"]:
            problems.append("%s has no integrity hash" % name)
    if problems:
        shown = problems[:8]
        more = "" if len(problems) <= 8 else "; and %d more" % (len(problems) - 8)
        return False, "; ".join(shown) + more
    return True, ("%d package(s) change in the lockfile, %d of them new; none adds an install "
                  "script and all come from the npm registry" % (touched, added))


def judge_checks(check_runs, statuses):
    """Judge every check on the head commit. Returns (ok, detail, waiting)."""
    if not isinstance(check_runs, list) or not isinstance(statuses, list):
        return False, "could not read the checks on the head commit", False
    latest = {}
    for run in check_runs:
        if not isinstance(run, dict) or not run.get("name"):
            return False, "a check on the head commit could not be read", False
        key = (run.get("app"), run["name"])
        if key not in latest or (run.get("id") or 0) > (latest[key].get("id") or 0):
            latest[key] = run
    failing, pending, passed = [], [], set()
    for (app, name), run in sorted(latest.items(), key=lambda item: item[0][1]):
        if run.get("status") != "completed":
            pending.append(name)
        elif run.get("conclusion") not in GREEN:
            failing.append("%s (%s)" % (name, run.get("conclusion")))
        elif run.get("conclusion") == "success" and app == ACTIONS_APP:
            passed.add(name)  # a named check counts only when CI itself reported it
    for status in statuses:
        if not isinstance(status, dict) or not status.get("context"):
            return False, "a status on the head commit could not be read", False
        if status.get("state") == "pending":
            pending.append(status["context"])
        elif status.get("state") != "success":
            failing.append("%s (%s)" % (status["context"], status.get("state")))
    missing = [name for name in MUST_PASS if name not in passed and name not in pending]
    missing = [name for name in missing if not any(f.startswith(name + " (") for f in failing)]
    if failing or missing:
        parts = []
        if failing:
            parts.append("not green: " + ", ".join(failing))
        if missing:
            parts.append("did not report a pass: " + ", ".join(missing))
        return False, "; ".join(parts), False
    if pending:
        return False, "not finished yet: " + ", ".join(sorted(set(pending))), True
    if not latest:
        return False, "no check has reported on the head commit", False
    return True, "all %d checks finished green" % (len(latest) + len(statuses)), False


def judge(evidence, expect_sha=None):
    """The whole verdict for one pull request, from the evidence `gather` collected."""
    checks = []

    def add(gate, ok, detail, waiting=False):
        checks.append({"gate": gate, "ok": bool(ok), "detail": detail,
                       "waiting": bool(waiting) and not ok})

    def table(key):
        value = evidence.get(key)
        return value if isinstance(value, dict) else None

    def rows(key):
        value = evidence.get(key)
        return value if isinstance(value, list) else None

    pr = table("pr")
    meta = table("meta")
    if pr is None or meta is None:
        add("open", False, "could not read the pull request from GitHub")
        return _verdict(checks, None, None)

    user = pr.get("user") or {}
    head = pr.get("head") or {}
    base = pr.get("base") or {}
    head_sha = head.get("sha") if isinstance(head.get("sha"), str) else ""

    is_open = pr.get("state") == "open" and pr.get("merged") is False and pr.get("draft") is False
    add("open", is_open,
        "the pull request is open" if is_open else "the pull request is closed, merged or a draft")

    by_bot = user.get("login") == DEPENDABOT and user.get("type") == "Bot"
    add("author", by_bot,
        "Dependabot opened it" if by_bot else "it was opened by %s, not by Dependabot" % user.get("login"))

    repo = meta.get("repo")
    same_repo = bool(repo) and head.get("repo") == repo and base.get("repo") == repo
    on_default = bool(meta.get("default_branch")) and base.get("ref") == meta.get("default_branch")
    if not same_repo:
        add("branch", False, "its branch is not in this repository")
    elif not on_default:
        add("branch", False, "it targets `%s`, not the default branch" % base.get("ref"))
    else:
        add("branch", True, "a branch of this repository, into `%s`" % base.get("ref"))

    if not SHA.match(head_sha):
        add("head", False, "could not read its head commit")
    elif expect_sha is not None and head_sha != expect_sha:
        add("head", False, "its head moved to %s after CI passed on %s"
            % (head_sha[:7], str(expect_sha)[:7]))
    else:
        add("head", True, "its head is %s" % head_sha[:7])

    commits = rows("commits")
    if commits is None:
        add("commits", False, "could not read its commits")
    elif not commits or len(commits) != pr.get("commits"):
        add("commits", False, "could not read all of its commits")
    else:
        strangers = [str(c.get("sha"))[:7] for c in commits
                     if not isinstance(c, dict) or c.get("author") != DEPENDABOT
                     or c.get("verified") is not True]
        if strangers:
            add("commits", False,
                "%d commit(s) are not Dependabot's own signed commits (%s), so a person "
                "should read this one" % (len(strangers), ", ".join(strangers[:5])))
        else:
            add("commits", True, "all %d commit(s) are Dependabot's, signature verified" % len(commits))

    files = rows("files")
    names = []
    if files is None:
        add("files", False, "could not read the list of changed files")
    elif not files or len(files) != pr.get("changed_files"):
        add("files", False, "could not read all of the changed files")
    else:
        names = [f.get("filename") for f in files if isinstance(f, dict)]
        outside = [str(f.get("filename") if isinstance(f, dict) else f) for f in files
                   if not isinstance(f, dict) or f.get("filename") not in ALLOWED_FILES
                   or f.get("status") != "modified"]
        if outside:
            add("files", False, "it changes more than package.json and package-lock.json: "
                + ", ".join(outside[:6]))
        else:
            add("files", True, "it changes only " + " and ".join(sorted(names)))

    if MANIFEST in names:
        manifest_ok, manifest_detail, versions_ok, versions_detail = judge_manifest(
            evidence.get("package_base"), evidence.get("package_head"))
        add("manifest", manifest_ok, manifest_detail)
        add("versions", versions_ok, versions_detail)
    else:
        add("manifest", True, "package.json does not change")
        add("versions", True, "no version range changes; the lockfile moves inside the ranges")

    if LOCKFILE in names:
        lock_ok, lock_detail = judge_lockfile(evidence.get("lock_base"), evidence.get("lock_head"))
        add("lockfile", lock_ok, lock_detail)
    else:
        add("lockfile", True, "package-lock.json does not change")

    checks_ok, checks_detail, checks_waiting = judge_checks(rows("check_runs"), rows("statuses"))
    add("checks", checks_ok, checks_detail, checks_waiting)

    if pr.get("mergeable") is False or pr.get("mergeable_state") == "dirty":
        add("mergeable", False, "it conflicts with the default branch; Dependabot rebases it by itself")
    elif pr.get("mergeable") is None or pr.get("mergeable_state") == "unknown":
        add("mergeable", False, "GitHub has not worked out yet whether it merges cleanly", True)
    else:
        add("mergeable", True, "GitHub reports no conflict (%s)" % pr.get("mergeable_state"))

    return _verdict(checks, pr.get("number"), head_sha or None)


def _verdict(checks, number, head_sha):
    failed = [c for c in checks if not c["ok"]]
    held = [c["gate"] for c in failed]
    pending = bool(failed) and all(c["waiting"] for c in failed)
    return {
        "qualifies": not failed,
        "pending": pending,
        "tell": bool(failed) and not pending and any(g in CONTENT_GATES for g in held),
        "held": held,
        "checks": checks,
        "pr": number,
        "head_sha": head_sha,
    }


def explain(verdict, held_only=False):
    """Markdown for the run summary (every gate) or for a comment (the holds only)."""
    lines = []
    for check in verdict.get("checks", []):
        if held_only:
            if not check["ok"]:
                lines.append("- %s" % check["detail"])
        else:
            mark = "pass" if check["ok"] else "wait" if check["waiting"] else "HOLD"
            lines.append("- **%s** `%s`: %s" % (mark, check["gate"], check["detail"]))
    return "\n".join(lines)


# ── reading GitHub (GET only) ───────────────────────────────────────────────────────────


class GatherError(Exception):
    pass


def _run(argv):
    """Run one `gh` command, retrying a failure twice. Returns its output as text."""
    problem = ""
    for attempt in range(3):
        proc = subprocess.run(argv, capture_output=True, text=True)
        if proc.returncode == 0:
            return proc.stdout
        problem = (proc.stderr or proc.stdout).strip()[:300]
        time.sleep(2 + 3 * attempt)
    raise GatherError("`%s` failed: %s" % (" ".join(argv[:2] + [argv[-1]]), problem))


def _get(path, jq=None, raw=False, paginate=False):
    """One GET against the GitHub API. No flag here can turn it into a write."""
    argv = ["gh", "api"]
    if raw:
        argv += ["-H", "Accept: application/vnd.github.raw+json"]
    if paginate:
        argv.append("--paginate")
    if jq:
        argv += ["--jq", jq]
    argv.append(path)
    return _run(argv)


def _json_lines(text):
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def _need(pattern, value, what):
    if not isinstance(value, str) or not pattern.match(value):
        raise GatherError("not a valid %s: %r" % (what, value))
    return value


PR_FIELDS = ("{number, state, draft, merged, mergeable, mergeable_state, commits, changed_files, "
             "user: {login: .user.login, type: .user.type}, "
             "head: {sha: .head.sha, ref: .head.ref, repo: (.head.repo.full_name // null)}, "
             "base: {sha: .base.sha, ref: .base.ref, repo: (.base.repo.full_name // null)}}")


def find_pull(repo, sha, branch):
    """The number of the open pull request whose head is `branch` at `sha`, or None."""
    _need(REPO, repo, "repository")
    _need(SHA, sha, "commit")
    found = _json_lines(_get(
        "repos/%s/commits/%s/pulls?per_page=100" % (repo, sha), paginate=True,
        jq=".[] | {number, state, sha: .head.sha, ref: .head.ref}"))
    for pull in found:
        if pull.get("state") == "open" and pull.get("sha") == sha and pull.get("ref") == branch:
            return pull.get("number")
    return None


def collect(repo, number):
    """Read everything `judge` needs about one pull request. Returns it keyed as judge reads it."""
    _need(REPO, repo, "repository")
    number = int(number)
    evidence = {}

    default_branch = _json_lines(_get("repos/%s" % repo, jq="{b: .default_branch}"))[0]["b"]
    pr = _json_lines(_get("repos/%s/pulls/%d" % (repo, number), jq=PR_FIELDS))[0]
    evidence["pr"] = pr
    head_sha = _need(SHA, (pr.get("head") or {}).get("sha"), "head commit")
    base_sha = _need(SHA, (pr.get("base") or {}).get("sha"), "base commit")

    evidence["commits"] = _json_lines(_get(
        "repos/%s/pulls/%d/commits?per_page=100" % (repo, number), paginate=True,
        jq=".[] | {sha, author: (.author.login // null), verified: .commit.verification.verified}"))
    evidence["files"] = _json_lines(_get(
        "repos/%s/pulls/%d/files?per_page=100" % (repo, number), paginate=True,
        jq=".[] | {filename, status}"))
    evidence["check_runs"] = _json_lines(_get(
        "repos/%s/commits/%s/check-runs?per_page=100" % (repo, head_sha), paginate=True,
        jq=".check_runs[] | {id, name, status, conclusion, app: (.app.slug // null)}"))
    evidence["statuses"] = _json_lines(_get(
        "repos/%s/commits/%s/status?per_page=100" % (repo, head_sha), paginate=True,
        jq=".statuses[] | {context, state}"))

    # The pull request's own diff starts at the merge base, not at today's default branch:
    # comparing against the tip would blame this update for what others merged since.
    merge_base = _json_lines(_get(
        "repos/%s/compare/%s...%s" % (repo, base_sha, head_sha),
        jq="{sha: .merge_base_commit.sha}"))[0]["sha"]
    _need(SHA, merge_base, "merge base")
    changed = [f.get("filename") for f in evidence["files"]]
    for path, stem in ((MANIFEST, "package"), (LOCKFILE, "lock")):
        if path in changed:
            evidence[stem + "_base"] = _get(
                "repos/%s/contents/%s?ref=%s" % (repo, path, merge_base), raw=True)
            evidence[stem + "_head"] = _get(
                "repos/%s/contents/%s?ref=%s" % (repo, path, head_sha), raw=True)
    evidence["meta"] = {"repo": repo, "pr": number, "default_branch": default_branch,
                        "head_sha": head_sha, "merge_base": merge_base}
    return evidence


def gather(repo, number, out):
    """Write what `collect` reads into the folder `out`, one file for each piece."""
    evidence = collect(repo, number)
    os.makedirs(out, exist_ok=True)
    for key, name, is_json in EVIDENCE_FILES:
        if key not in evidence:
            continue
        with open(os.path.join(out, name), "w", encoding="utf-8") as handle:
            if is_json:
                json.dump(evidence[key], handle, indent=1)
            else:
                handle.write(evidence[key])


def load_evidence(folder):
    """Read a folder `gather` wrote. Anything missing or unreadable comes back as None."""
    evidence = {}
    for key, name, is_json in EVIDENCE_FILES:
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                evidence[key] = json.load(handle) if is_json else handle.read()
        except (OSError, ValueError):
            evidence[key] = None
    return evidence


# ── selftest ────────────────────────────────────────────────────────────────────────────

HEAD = "a" * 40
BASE = "b" * 40
MERGE_BASE = "c" * 40
NPM = REGISTRY


def _package(dependencies=None, dev=None, **extra):
    doc = {"name": "app", "scripts": {"build": "vite build"},
           "dependencies": dependencies if dependencies is not None else {"react": "^18.3.1"},
           "devDependencies": dev if dev is not None else {"vite": "^8.3.5", "sharp": "^0.35.5"}}
    doc.update(extra)
    return json.dumps(doc)


def _entry(version, **extra):
    entry = {"version": version, "resolved": NPM + "x/-/x-%s.tgz" % version,
             "integrity": "sha512-" + version}
    entry.update(extra)
    return entry


def _lock(packages=None, version=2):
    table = {"": {"name": "app"}, "node_modules/vite": _entry("8.3.5"),
             "node_modules/sharp": _entry("0.35.5", hasInstallScript=True)}
    if packages:
        table.update(packages)
    return json.dumps({"lockfileVersion": version, "packages": table})


def _green_runs():
    names = list(MUST_PASS) + ["Deno", "PR base", "CodeQL"]
    runs = [{"id": 100 + i, "name": name, "status": "completed", "conclusion": "success",
             "app": "github-actions"} for i, name in enumerate(names)]
    runs[-1]["conclusion"] = "skipped"
    return runs


def _qualifying():
    return {
        "meta": {"repo": "owner/app", "pr": 7, "default_branch": "main",
                 "head_sha": HEAD, "merge_base": MERGE_BASE},
        "pr": {"number": 7, "state": "open", "draft": False, "merged": False,
               "mergeable": True, "mergeable_state": "clean", "commits": 1, "changed_files": 2,
               "user": {"login": DEPENDABOT, "type": "Bot"},
               "head": {"sha": HEAD, "ref": "dependabot/npm_and_yarn/minor-and-patch-1", "repo": "owner/app"},
               "base": {"sha": BASE, "ref": "main", "repo": "owner/app"}},
        "commits": [{"sha": HEAD, "author": DEPENDABOT, "verified": True}],
        "files": [{"filename": MANIFEST, "status": "modified"},
                  {"filename": LOCKFILE, "status": "modified"}],
        "check_runs": _green_runs(),
        "statuses": [{"context": "Vercel", "state": "success"}],
        "package_base": _package(),
        "package_head": _package(dev={"vite": "^8.4.4", "sharp": "^0.35.5"}),
        "lock_base": _lock(),
        "lock_head": _lock({"node_modules/vite": _entry("8.4.4"),
                            "node_modules/rollup-extra": _entry("1.0.0")}),
    }


def selftest():
    failures = []
    count = [0]

    def expect(name, condition):
        count[0] += 1
        if not condition:
            failures.append(name)

    def case(name, change, held=(), pending=False, expect_sha=HEAD):
        evidence = _qualifying()
        change(evidence)
        verdict = judge(evidence, expect_sha=expect_sha)
        expect(name + " [held %r, got %r]" % (sorted(held), sorted(verdict["held"])),
               sorted(verdict["held"]) == sorted(held))
        expect(name + " [qualifies]", verdict["qualifies"] == (not held))
        expect(name + " [pending]", verdict["pending"] == pending)
        return verdict

    def put(path, value):
        def change(evidence):
            target = evidence
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
        return change

    # The baseline qualifies, and says nothing on the pull request.
    verdict = case("a minor npm update with every check green", lambda e: None)
    expect("baseline does not ask for a comment", verdict["tell"] is False)
    case("the same without an expected commit", lambda e: None, expect_sha=None)

    # open, author, branch, head
    case("a closed pull request", put(("pr", "state"), "closed"), held=["open"])
    case("a merged pull request", put(("pr", "merged"), True), held=["open"])
    case("a draft", put(("pr", "draft"), True), held=["open"])
    case("opened by a person", put(("pr", "user"), {"login": "someone", "type": "User"}), held=["author"])
    case("a user who took the name", put(("pr", "user"), {"login": DEPENDABOT, "type": "User"}), held=["author"])
    case("a branch in a fork", put(("pr", "head", "repo"), "stranger/app"), held=["branch"])
    case("a head repository that is gone", put(("pr", "head", "repo"), None), held=["branch"])
    case("based on another branch", put(("pr", "base", "ref"), "feat/x"), held=["branch"])
    case("head moved after CI passed", lambda e: None, held=["head"], expect_sha="d" * 40)
    case("no head commit", put(("pr", "head", "sha"), None), held=["head"])
    case("no head commit and nothing to compare it with", put(("pr", "head", "sha"), None),
         held=["head"], expect_sha=None)

    # commits
    case("a commit by someone else",
         lambda e: (e["commits"].append({"sha": "e" * 40, "author": "braedensc", "verified": True}),
                    e["pr"].__setitem__("commits", 2)), held=["commits"])
    case("a commit that only claims to be Dependabot's",
         put(("commits",), [{"sha": HEAD, "author": DEPENDABOT, "verified": False}]), held=["commits"])
    case("a commit with no known author",
         put(("commits",), [{"sha": HEAD, "author": None, "verified": True}]), held=["commits"])
    case("fewer commits read than the pull request has", put(("pr", "commits"), 3), held=["commits"])
    case("no commits read", put(("commits",), []), held=["commits"])
    case("commits unreadable", put(("commits",), None), held=["commits"])

    # files
    def with_file(filename, status="modified"):
        def change(evidence):
            evidence["files"].append({"filename": filename, "status": status})
            evidence["pr"]["changed_files"] = len(evidence["files"])
        return change

    case("it also changes source", with_file("src/main.tsx"), held=["files"])
    case("it also changes a workflow", with_file(".github/workflows/ci.yml"), held=["files"])
    case("it also changes a nested manifest", with_file("supabase/functions/package.json"), held=["files"])
    case("it adds a file", with_file(".npmrc", "added"), held=["files"])
    case("the lockfile is renamed",
         put(("files",), [{"filename": MANIFEST, "status": "modified"},
                          {"filename": LOCKFILE, "status": "renamed"}]), held=["files"])
    case("fewer files read than changed", put(("pr", "changed_files"), 9), held=["files"])
    case("files unreadable", put(("files",), None), held=["files"])
    verdict = case("no files read", put(("files",), []), held=["files"])
    expect("a content hold asks for a comment", verdict["tell"] is True)

    # manifest and versions
    def head_package(**kwargs):
        return put(("package_head",), _package(**kwargs))

    case("a patch update", head_package(dev={"vite": "^8.3.6", "sharp": "^0.35.5"}))
    case("a patch of a 0.x package", head_package(dev={"vite": "^8.3.5", "sharp": "^0.35.6"}))
    case("a major update", head_package(dependencies={"react": "^19.0.0"}), held=["versions"])
    case("a new minor of a 0.x package",
         head_package(dev={"vite": "^8.3.5", "sharp": "^0.36.0"}), held=["versions"])
    case("a downgrade", head_package(dev={"vite": "^8.2.0", "sharp": "^0.35.5"}), held=["versions"])
    case("a range that changes shape",
         head_package(dev={"vite": "8.4.4", "sharp": "^0.35.5"}), held=["versions"])
    case("a version that is not a plain range",
         head_package(dev={"vite": "github:someone/vite", "sharp": "^0.35.5"}), held=["versions"])
    case("a version that is not text",
         head_package(dev={"vite": 8, "sharp": "^0.35.5"}), held=["versions"])
    case("a dependency added",
         head_package(dev={"vite": "^8.3.5", "sharp": "^0.35.5", "left-pad": "^1.0.0"}), held=["manifest"])
    case("a dependency removed", head_package(dev={"vite": "^8.3.5"}), held=["manifest"])
    case("a script changed", head_package(scripts={"build": "vite build && curl x"}), held=["manifest"])
    case("a new top-level field", head_package(overrides={"x": "1.0.0"}), held=["manifest"])
    case("a section that is not a table", head_package(dev=["vite"]), held=["manifest"])
    case("package.json that does not parse", put(("package_head",), "{"), held=["manifest", "versions"])
    case("package.json missing from the evidence", put(("package_base",), None), held=["manifest", "versions"])

    def lockfile_only(evidence):
        evidence["files"] = [{"filename": LOCKFILE, "status": "modified"}]
        evidence["pr"]["changed_files"] = 1
        evidence["package_base"] = evidence["package_head"] = None
    case("a lockfile-only update", lockfile_only)

    # lockfile
    def head_lock(packages, **kwargs):
        return put(("lock_head",), _lock(packages, **kwargs))

    case("a new package that runs an install script",
         head_lock({"node_modules/evil": _entry("1.0.0", hasInstallScript=True)}), held=["lockfile"])
    case("an existing package that gains an install script",
         head_lock({"node_modules/vite": _entry("8.4.4", hasInstallScript=True)}), held=["lockfile"])
    case("a package that already ran one moves up",
         head_lock({"node_modules/sharp": _entry("0.35.6", hasInstallScript=True)}))
    case("a package from another host",
         head_lock({"node_modules/vite": dict(_entry("8.4.4"), resolved="https://example.com/v.tgz")}),
         held=["lockfile"])
    case("a package with a lookalike host",
         head_lock({"node_modules/vite": dict(_entry("8.4.4"),
                                             resolved="https://registry.npmjs.org.evil.io/v.tgz")}),
         held=["lockfile"])
    case("a package with no source",
         head_lock({"node_modules/vite": {"version": "8.4.4", "integrity": "sha512-x"}}), held=["lockfile"])
    case("a link to a local folder",
         head_lock({"node_modules/local": {"resolved": "packages/local", "link": True}}), held=["lockfile"])
    case("a package with no integrity hash",
         head_lock({"node_modules/vite": {"version": "8.4.4", "resolved": NPM + "v.tgz"}}), held=["lockfile"])
    case("a bundled package", head_lock({"node_modules/a/node_modules/b": {"version": "1.0.0", "inBundle": True}}))
    case("a package entry that is not a table", head_lock({"node_modules/vite": "8.4.4"}), held=["lockfile"])
    case("a different lockfile format", head_lock(None, version=3), held=["lockfile"])
    case("a lockfile that does not parse", put(("lock_head",), "not json"), held=["lockfile"])
    case("a lockfile with no packages table", put(("lock_head",), json.dumps({"lockfileVersion": 2})),
         held=["lockfile"])
    case("a lockfile missing from the evidence", put(("lock_base",), None), held=["lockfile"])

    # checks
    def run_named(name, **fields):
        def change(evidence):
            for run in evidence["check_runs"]:
                if run["name"] == name:
                    run.update(fields)
        return change

    verdict = case("a required check failed", run_named("Lint", conclusion="failure"), held=["checks"])
    expect("a red check asks for no comment", verdict["tell"] is False)
    case("a check that is not required failed", run_named("Deno", conclusion="failure"), held=["checks"])
    case("a check was cancelled", run_named("Deno", conclusion="cancelled"), held=["checks"])
    case("a check timed out", run_named("Test", conclusion="timed_out"), held=["checks"])
    case("a check is still running", run_named("Deno", status="in_progress", conclusion=None),
         held=["checks"], pending=True)
    case("a named check is still queued", run_named("Test", status="queued", conclusion=None),
         held=["checks"], pending=True)
    case("a named check was skipped", run_named("E2E (smoke)", conclusion="skipped"), held=["checks"])
    case("a named check did not report",
         lambda e: e.__setitem__("check_runs", [r for r in e["check_runs"] if r["name"] != "Typecheck"]),
         held=["checks"])
    case("a named check that only another app reported", run_named("Lint", app="some-other-app"),
         held=["checks"])
    case("another check was skipped", run_named("Deno", conclusion="skipped"))
    case("another check is neutral", run_named("Deno", conclusion="neutral"))
    case("a status failed", put(("statuses",), [{"context": "Vercel", "state": "failure"}]), held=["checks"])
    case("a status errored", put(("statuses",), [{"context": "Vercel", "state": "error"}]), held=["checks"])
    case("a status is pending", put(("statuses",), [{"context": "Vercel", "state": "pending"}]),
         held=["checks"], pending=True)
    case("one check red and one running",
         lambda e: (run_named("Lint", conclusion="failure")(e),
                    run_named("Deno", status="in_progress", conclusion=None)(e)), held=["checks"])
    case("no status at all", put(("statuses",), []))
    case("no check at all", put(("check_runs",), []), held=["checks"])
    case("checks unreadable", put(("check_runs",), None), held=["checks"])
    case("statuses unreadable", put(("statuses",), None), held=["checks"])
    case("an older run of a check failed and a newer one passed",
         lambda e: e["check_runs"].append({"id": 1, "name": "Lint", "status": "completed",
                                           "conclusion": "failure", "app": "github-actions"}))
    case("a newer run of a check failed after an older one passed",
         lambda e: e["check_runs"].append({"id": 999, "name": "Lint", "status": "completed",
                                           "conclusion": "failure", "app": "github-actions"}),
         held=["checks"])
    case("an older run was cancelled and a newer one passed",
         lambda e: e["check_runs"].append({"id": 2, "name": "Test", "status": "completed",
                                           "conclusion": "cancelled", "app": "github-actions"}))

    # mergeable
    case("a conflict", put(("pr", "mergeable"), False), held=["mergeable"])
    case("a conflict by state", put(("pr", "mergeable_state"), "dirty"), held=["mergeable"])
    case("mergeability not worked out yet", put(("pr", "mergeable"), None), held=["mergeable"], pending=True)
    case("mergeability unknown", put(("pr", "mergeable_state"), "unknown"), held=["mergeable"], pending=True)
    case("a running check and unknown mergeability",
         lambda e: (run_named("Deno", status="queued", conclusion=None)(e),
                    e["pr"].__setitem__("mergeable", None)), held=["checks", "mergeable"], pending=True)
    case("a red check and unknown mergeability",
         lambda e: (run_named("Lint", conclusion="failure")(e),
                    e["pr"].__setitem__("mergeable", None)), held=["checks", "mergeable"])

    # Evidence that is not there holds everything it would have decided.
    empty = judge(load_evidence(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                             "no-such-evidence-folder")))
    expect("no evidence does not qualify", empty["qualifies"] is False and empty["held"] == ["open"])
    expect("no evidence is not pending", empty["pending"] is False)
    partial = judge({"meta": _qualifying()["meta"], "pr": _qualifying()["pr"]}, expect_sha=HEAD)
    expect("a pull request with nothing else read holds on every reading gate",
           set(partial["held"]) == {"commits", "files", "checks"})
    expect("explain names every gate",
           all("`%s`" % c["gate"] in explain(partial) for c in partial["checks"]))
    expect("explain for a comment lists only the holds",
           explain(partial, held_only=True).count("\n") + 1 == len(partial["held"]))

    # Reading GitHub: every call is a GET, and a bad argument never reaches a URL.
    calls = []
    sample = _qualifying()
    answers = [  # the most specific path first; the last one must match exactly
        ("commits/%s/pulls" % HEAD, json.dumps({"number": 7, "state": "open", "sha": HEAD,
                                                "ref": "dependabot/npm_and_yarn/x"}) + "\n"),
        ("/check-runs", "".join(json.dumps(r) + "\n" for r in sample["check_runs"])),
        ("/status", "".join(json.dumps(s) + "\n" for s in sample["statuses"])),
        ("/compare/", json.dumps({"sha": MERGE_BASE}) + "\n"),
        ("/contents/package-lock.json?ref=" + MERGE_BASE, sample["lock_base"]),
        ("/contents/package-lock.json?ref=" + HEAD, sample["lock_head"]),
        ("/contents/package.json?ref=" + MERGE_BASE, sample["package_base"]),
        ("/contents/package.json?ref=" + HEAD, sample["package_head"]),
        ("/pulls/7/commits", "".join(json.dumps(c) + "\n" for c in sample["commits"])),
        ("/pulls/7/files", "".join(json.dumps(f) + "\n" for f in sample["files"])),
        ("/pulls/7", json.dumps(sample["pr"]) + "\n"),
    ]

    def fake_run(argv):
        calls.append(list(argv))
        for fragment, answer in answers:
            if fragment in argv[-1]:
                return answer
        if argv[-1] == "repos/owner/app":
            return '{"b": "main"}\n'
        raise GatherError("unexpected call %r" % argv[-1])

    global _run
    real_run = _run
    _run = fake_run
    try:
        collected = collect("owner/app", 7)
        found = find_pull("owner/app", HEAD, "dependabot/npm_and_yarn/x")
        other = find_pull("owner/app", HEAD, "dependabot/npm_and_yarn/another")
        asked_before_refusals = len(calls)
        refused = []
        for bad_repo in ("owner/app/../x", "owner", "owner/app?x=1", "owner/app -X POST"):
            try:
                collect(bad_repo, 7)
                refused.append(False)
            except GatherError:
                refused.append(True)
        try:
            find_pull("owner/app", "HEAD; rm", "x")
            refused.append(False)
        except GatherError:
            refused.append(True)
        asked_after_refusals = len(calls)
    finally:
        _run = real_run
    expect("find returns the pull request on that branch and commit", found == 7)
    expect("find returns nothing for another branch", other is None)
    expect("collect reads every piece of evidence the table names",
           set(collected) == set(key for key, _name, _json in EVIDENCE_FILES))
    expect("what collect reads, judge passes", judge(collected, expect_sha=HEAD)["qualifies"] is True)
    expect("the manifests are read at the merge base, not at the base branch's tip",
           any(c[-1].endswith("package.json?ref=" + MERGE_BASE) for c in calls)
           and not any(c[-1].endswith("?ref=" + BASE) for c in calls))
    writes = ("-X", "--method", "-f", "-F", "--field", "--raw-field", "--input")
    expect("every call is `gh api`", bool(calls) and all(c[:2] == ["gh", "api"] for c in calls))
    expect("no call carries a flag that makes it a write",
           not any(flag in call for call in calls for flag in writes))
    expect("every call reads this repository",
           all(c[-1].startswith("repos/owner/app") for c in calls))
    expect("a bad repository name or commit is refused", all(refused) and len(refused) == 5)
    expect("a refused argument never reaches GitHub",
           asked_before_refusals > 0 and asked_after_refusals == asked_before_refusals)
    expect("the evidence table has one file for each key",
           len(set(name for _key, name, _json in EVIDENCE_FILES)) == len(EVIDENCE_FILES))

    # This file, the workflow and CI must agree.
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        with open(os.path.join(root, ".github", "workflows", "ci.yml"), encoding="utf-8") as handle:
            ci = handle.read()
        with open(os.path.join(root, ".github", "workflows", "dependabot-merge.yml"),
                  encoding="utf-8") as handle:
            workflow = handle.read()
    except OSError:
        ci = workflow = ""
    expect("ci.yml and the merge workflow can be read", bool(ci) and bool(workflow))
    for name in MUST_PASS:
        expect("ci.yml has a job named %r" % name,
               re.search(r"^    name: %s$" % re.escape(name), ci, re.M) is not None)
    expect("ci.yml can be started by hand, which the workflow does after a merge",
           re.search(r"^  workflow_dispatch:", ci, re.M) is not None)
    expect("the workflow tells the gate which commit CI passed on", "--expect-sha" in workflow)
    expect("the workflow merges only the commit it judged", "-f sha=" in workflow)
    expect("the workflow merges in one place", workflow.count("/merge\"") == 1)
    expect("the workflow never runs on the pull request's own copy",
           re.search(r"^  pull_request", workflow, re.M) is None)

    if failures:
        print("FAIL: %d of %d Dependabot merge gate check(s) failed:" % (len(failures), count[0]))
        for name in failures:
            print("  - " + name)
        return 1
    print("OK: %d Dependabot merge gate check(s) passed" % count[0])
    return 0


# ── command line ────────────────────────────────────────────────────────────────────────


def main(argv=None):
    parser = argparse.ArgumentParser(description="The gate for the Dependabot merge workflow.")
    parser.add_argument("--selftest", action="store_true")
    sub = parser.add_subparsers(dest="command")
    p_find = sub.add_parser("find")
    p_find.add_argument("--repo", required=True)
    p_find.add_argument("--sha", required=True)
    p_find.add_argument("--branch", required=True)
    p_gather = sub.add_parser("gather")
    p_gather.add_argument("--repo", required=True)
    p_gather.add_argument("--pr", required=True, type=int)
    p_gather.add_argument("--out", required=True)
    p_decide = sub.add_parser("decide")
    p_decide.add_argument("--evidence", required=True)
    p_decide.add_argument("--expect-sha")
    p_explain = sub.add_parser("explain")
    p_explain.add_argument("--verdict", required=True)
    p_explain.add_argument("--held-only", action="store_true")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()
    try:
        if args.command == "find":
            number = find_pull(args.repo, args.sha, args.branch)
            if number is not None:
                print(number)
            return 0
        if args.command == "gather":
            gather(args.repo, args.pr, args.out)
            return 0
    except GatherError as err:
        print("FAIL: could not read GitHub: %s" % err, file=sys.stderr)
        return 1
    if args.command == "decide":
        print(json.dumps(judge(load_evidence(args.evidence), expect_sha=args.expect_sha), indent=1))
        return 0
    if args.command == "explain":
        with open(args.verdict, encoding="utf-8") as handle:
            print(explain(json.load(handle), held_only=args.held_only))
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
