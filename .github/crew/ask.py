"""What release.py and merge.py share: how they ask GitHub, read their settings, and look at the checks.

Not being able to look is never a yes. What can't be read raises CannotLook. That is a No, and a No ends the program
with 1. The only way to GitHub is `gh api`, which is there on GitHub's own machines. It takes its key from GH_TOKEN.

Python 3.9 or newer, nothing to install.
"""
import datetime
import json
import os
import pathlib
import re
import subprocess
import time
import urllib.parse

SETTINGS = pathlib.Path(__file__).resolve().parent / "settings.json"
WHERE = ".github/crew/settings.json"
COMMIT = re.compile(r"[0-9a-f]{40}")
PROJECT = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
PERSON = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,59}")
BRANCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,99}")
TAGS = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,59}\*")
NO_RESULT = ("skipped", "neutral")       # the check was there and looked at nothing
AT_ONCE = 100                            # GitHub gives a list in pages of at most so many


class No(Exception):
    """The answer is no. Its text says why, for a person."""


class CannotLook(No):
    """GitHub, or a file, gave no answer that can be used. That is never a yes."""


class Refused(CannotLook):
    """GitHub said no to one request. `code` is its number, like 404."""

    def __init__(self, code, text):
        super().__init__(text)
        self.code = code


def plain(text, longest=200):
    """Text from outside, on one line. It can't end a line, give the machine an order, or call somebody by name."""
    text = " ".join("".join(c if c.isprintable() else " " for c in str(text)).split())
    text = text.replace("::", ": :").replace("`", "'")
    return text if len(text) <= longest else text[:longest - 3] + "..."


def code(text):
    """The same between code marks, for a comment: there an @ calls nobody and a < is only a sign."""
    return "`" + plain(text).replace("<!--", "< !--") + "`"


def listed(words):
    words = list(words)
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def moment(text):
    """A time as GitHub writes it, like 2027-01-13T14:08:30Z."""
    try:
        return datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        raise CannotLook("GitHub gave a time that can't be read.")


def settings(file=SETTINGS):
    """The settings beside this file. A rule that can't be read must not let anything through."""
    try:
        found = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise CannotLook(f"I can't read {WHERE}. It has the rules, so nothing goes on without it.")
    return understood(found)


def understood(found):
    """The settings, if each of them can be read. make_files.py asks here too, before it writes them."""
    def need(good, what):
        if not good:
            raise No(f"{WHERE} has to be mended first: {what}.")

    def words(name):
        value = found.get(name)
        need(isinstance(value, list) and all(isinstance(word, str) and word.strip() for word in value),
             f"`{name}` is not a list of names")
        return value

    need(isinstance(found, dict), "it is not a list of settings in { }")
    people, crew = words("people"), found.get("crew")
    need(people and all(PERSON.fullmatch(name) for name in people), "`people` needs at least one GitHub name")
    need(crew is None or isinstance(crew, str) and PERSON.fullmatch(crew), "`crew` is not a GitHub name")
    need(crew is None or not same(crew, people), "the crew's account stands under `people`")
    tags, branch, folder = found.get("tags"), found.get("live_branch"), found.get("database")
    need(isinstance(tags, str) and TAGS.fullmatch(tags), "`tags` is not like release-* or v*")
    need(branch is None or isinstance(branch, str) and BRANCH.fullmatch(branch) and ".." not in branch,
         "`live_branch` is not the name of a branch")
    need(folder is None or isinstance(folder, str) and re.fullmatch(r"[A-Za-z0-9._/-]+", folder) and folder.strip("/")
         and ".." not in folder.split("/"), "`database` is not a folder of the project")
    need(not re.search(r"[*?\[\]\\]", "".join(words("safety_files"))),
         "`safety_files` has a pattern in it. Write folders like docs/ and files like CLAUDE.md, without a *")
    merges = found.get("merges")
    need(isinstance(merges, dict) and all(isinstance(merges.get(who), bool) for who in ("updates", "crew")),
         "`merges` needs `updates` and `crew`, each true or false")
    return {"people": people, "crew": crew, "tags": tags, "live_branch": branch,
            "database": folder.strip("/") if folder else None, "checks": words("checks"),
            "safety_files": words("safety_files"), "merges": {who: merges[who] is True for who in ("updates", "crew")}}


def same(name, names):
    """Is this one of these people? GitHub makes no difference between capitals and small letters."""
    return bool(name) and str(name).lower() in {known.lower() for known in names}


class GitHub:
    """Asks GitHub about one project. A test gives it a `run` of its own."""

    def __init__(self, project, run=subprocess.run, sleep=time.sleep):
        if not PROJECT.fullmatch(project or ""):
            raise CannotLook("GitHub did not say which project this is.")
        self.project, self.run, self.sleep = project, run, sleep

    def send(self, method, path, body=None, raw=False, tries=3):
        """One request. `path` is below repos/OWNER/NAME/, or from the top on with a / in front."""
        address = path[1:] if path.startswith("/") else f"repos/{self.project}/{path}".rstrip("/")
        words = ["gh", "api", "-X", method, address]
        words += ["-H", "Accept: application/vnd.github.raw+json"] if raw else []
        words += ["--input", "-"] if body is not None else []
        given, problem = None if body is None else json.dumps(body), ""
        for turn in range(tries):
            if turn:
                self.sleep(5 * turn)
            try:
                done = self.run(words, input=given, capture_output=True, text=True, encoding="utf-8", timeout=60)
            except (OSError, UnicodeError, subprocess.SubprocessError) as why:
                problem = type(why).__name__
                continue
            if done.returncode == 0:
                try:
                    return done.stdout if raw else json.loads(done.stdout) if done.stdout.strip() else None
                except ValueError:
                    problem = "the answer can't be read"
                    continue
            problem = plain(done.stderr or done.stdout)
            number = re.search(r"\(HTTP (\d{3})\)", done.stderr or "")
            number = int(number.group(1)) if number else 0
            too_many = number == 429 or number == 403 and "rate limit" in problem.lower()
            if 400 <= number < 500 and not too_many:
                raise Refused(number, f"GitHub refused: {problem}")
        raise CannotLook(f"GitHub gave no answer I can use, {tries} times ({problem}).")

    def get(self, path, gone=False, raw=False):
        """What stands there. With `gone`, None if GitHub says that there is nothing. An empty answer doesn't say so."""
        try:
            found = self.send("GET", path, raw=raw)
        except Refused as why:
            if gone and why.code == 404:
                return None
            raise
        if gone and not found:
            raise CannotLook("GitHub gave an empty answer.")
        return found

    def rows(self, path):
        """A list that comes in one piece. Something else in its place must not look like an empty list."""
        return entries(self.get(path))

    def all(self, path, key=None, pages=30):
        """A whole list, page by page. If a part of it is missing, that counts as not being able to look."""
        for turn in range(3):
            found, more = [], 0
            for page in range(1, pages + 1):
                answer = self.get(f"{path}{'&' if '?' in path else '?'}per_page={AT_ONCE}&page={page}")
                part = entries(answer.get(key) if key and isinstance(answer, dict) else answer)
                found += part
                if len(part) < AT_ONCE:
                    more = answer.get("total_count", 0) - len(found) if key else 0
                    break
            else:
                raise CannotLook("GitHub's list is longer than I can read.")
            if more <= 0:
                return found
            self.sleep(5)            # it grew while I read it
        raise CannotLook("GitHub did not give me the whole list.")


def entries(found):
    if not isinstance(found, list) or not all(isinstance(entry, dict) for entry in found):
        raise CannotLook("GitHub gave a list that can't be read.")
    return found


def quoted(name):
    """A name as a part of an address. A / stays."""
    return urllib.parse.quote(name, safe="/")


def runs_of(github, commit, events):
    """What GitHub's machines ran for this commit, when one of these events started it."""
    return [run for event in events
            for run in github.all(f"actions/runs?head_sha={commit}&event={event}", key="workflow_runs")]


def named_checks(github, runs, names):
    """How the checks stand that the settings name: {name: "good", "bad", "running" or "absent"}.

    Only a job counts that GitHub's machines ran for this commit. Whoever may push can report a check of any name by
    hand, for any commit. Such a check stands under the commit, and not in these lists.
    """
    newest = {}
    for run in runs:
        for job in github.all(f"actions/runs/{int(run['id'])}/jobs?filter=latest", key="jobs"):
            key = (run.get("workflow_id"), job.get("name"))       # two workflows can have a job of the same name
            if job.get("conclusion") not in NO_RESULT and job["id"] > newest.get(key, {"id": 0})["id"]:
                newest[key] = job
    busy = any(run.get("status") != "completed" for run in runs)  # a job that waits for another isn't in the list yet
    stand = {}
    for name in names:
        jobs = [job for (_, known), job in newest.items() if known == name]
        done = [job.get("conclusion") for job in jobs if job.get("status") == "completed"]
        if any(result != "success" for result in done):
            stand[name] = "bad"
        elif len(done) < len(jobs) or not jobs and busy:
            stand[name] = "running"
        else:
            stand[name] = "good" if jobs else "absent"
    return stand


def give(name, value, env=os.environ):
    """One answer for the other jobs. A line break in it could give them a second one, so there is none."""
    if env.get("GITHUB_OUTPUT"):
        with open(env["GITHUB_OUTPUT"], "a", encoding="utf-8") as file:
            file.write(f"{name}={plain(value, 900)}\n")


def say(text, env=os.environ):
    """On the page of the run, and in its log."""
    print(text)
    if env.get("GITHUB_STEP_SUMMARY"):
        with open(env["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
            file.write(text + "\n\n")
