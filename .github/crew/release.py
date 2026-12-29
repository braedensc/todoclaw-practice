"""A release of this project: may it go live, put it there, look whether it answers, and write down how it went.

    python3 release.py may      May this job touch what is live? It ends with 0 for yes. No, or not able to look: 1.
    python3 release.py set      The live branch gets the files of this release.
    python3 release.py look     Has the hosting service taken them over, and does the app answer?
    python3 release.py tell     Writes into the release's text on GitHub how it went.
    python3 release.py start    Starts the timed jobs whose time it is, at the version that is live.

The jobs in .github/workflows/ run it, and always the copy that is on the main branch now. An old release brings its own
old release.yml along and calls this newest program with it. So the five words above, the names of the variables that it
reads and of the answers that it gives stay as they are for ever.

What it goes by, and what nobody but the owner can change:
- The rules on GitHub: only the people in settings.json make a tag, nobody moves or deletes one, and only the helper
  adds to the live branch. Each commit there names its release, so that branch is the list of what was live.
- Who pressed: anybody who may push can start an old run again, or make a release out of a tag that is there. So each
  job that may use the live keys asks `may` first. It looks at the one who pressed and at the one who started it again.

Python 3.9 or newer, nothing to install.
"""
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from ask import (AT_ONCE, COMMIT, CannotLook, GitHub, No, Refused, code, give, listed, moment,  # noqa: E402
                 named_checks, plain, quoted, runs_of, same, say, settings)

COMMANDS = ("may", "set", "look", "tell", "start")
STARTER = "github-actions[bot]"          # the name under which on-time.yml starts a timed job
OF_GITHUB = ("github-actions", "github-advanced-security", "dependabot")     # their checks don't speak for the host
NOTHING = ("neutral", "skipped", "stale", "inactive")
WRONG = ("failure", "error", "timed_out", "cancelled", "action_required")
ON_THE_LIVE_BRANCH = re.compile(r"Release [0-9.]+\n.*\nTag: (\S+)\nCommit: ([0-9a-f]{40})\s*", re.S)
SAYS_ITS_COMMIT = re.compile(r"^Commit: *`?([0-9a-f]{40})`?\s*$", re.M)
FROM, TO = "<!-- how it went -->", "<!-- end of how it went -->"
TIMED = re.compile(r"((?:\S+\s+){4}\S+)\s+([A-Za-z0-9._-]+\.ya?ml)")


class Numbers:
    """Releases are called release-15 or v1.4.2. The pattern in the settings says which: one number, or three."""

    def __init__(self, pattern):
        self.front = pattern[:-1]
        self.parts = 3 if self.front.endswith("v") else 1
        self.form = re.compile(r"\.".join([r"(0|[1-9]\d{0,8})"] * self.parts))

    def read(self, tag):
        """(15,) or (1, 4, 2). None if it is no release of this project."""
        fits = self.form.fullmatch(tag[len(self.front):]) if tag.startswith(self.front) else None
        return tuple(int(part) for part in fits.groups()) if fits else None

    def text(self, number):
        return ".".join(str(part) for part in number)

    def tag(self, number):
        return self.front + self.text(number)

    def name(self, number):
        return "Release " + self.text(number)


def knock(address):
    """The numbers that an address answers with: without following it somewhere else, and with. [] is no answer."""
    class Stay(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *_):
            return None

    numbers = []
    for more in ([Stay()], []):
        try:
            request = urllib.request.Request(address, headers={"User-Agent": "release-check"})
            with urllib.request.build_opener(*more).open(request, timeout=20) as answer:
                numbers.append(answer.status)
        except urllib.error.HTTPError as why:
            numbers.append(why.code)
        except (OSError, ValueError):
            pass
    return numbers


class Release:
    def __init__(self, github, env, rules, now, sleep, knock):
        self.github, self.env, self.rules, self.now, self.sleep, self.knock = github, env, rules, now, sleep, knock
        self.numbers = Numbers(rules["tags"])
        self.branch = rules["live_branch"]
        self.page = f"{env.get('GITHUB_SERVER_URL') or 'https://github.com'}/{github.project}"

    # What started this run

    def event(self):
        try:
            with open(self.env["GITHUB_EVENT_PATH"], encoding="utf-8") as file:
                return json.load(file)
        except (KeyError, OSError, ValueError):
            raise CannotLook("GitHub did not say what started this run.")

    def who(self, *more):
        """Both have to be allowed: the one who pressed, and the one who started the run again."""
        for name in (self.env.get("GITHUB_ACTOR"), self.env.get("GITHUB_TRIGGERING_ACTOR")):
            if not same(name, self.rules["people"]) and name not in more:
                raise No(f"Only {listed(self.rules['people'])} may change what is live. "
                         f"{plain(name or 'Somebody without a name')} started this.")

    def version(self):
        """The tag, its number and its commit. A tag can't be moved. If this one was, nothing goes on."""
        place, commit = self.env.get("GITHUB_REF") or "", self.env.get("GITHUB_SHA") or ""
        tag = place[len("refs/tags/"):] if place.startswith("refs/tags/") else ""
        number = self.numbers.read(tag)
        if number is None:
            raise No(f"{plain(place) or 'This'} is no release of this project. A release is called like "
                     f"{self.numbers.tag((1, 4, 2)[:self.numbers.parts])}.")
        there = self.github.get(f"commits/tags/{quoted(tag)}", gone=True)
        if not COMMIT.fullmatch(commit) or not there or there["sha"] != commit:
            raise No(f"The tag {tag} no longer stands at the commit of this run.")
        return tag, number, commit

    def published(self, tag, commit):
        """Is the release still there? Whoever deletes it before it is live stops it.

        And is it the version that was meant? The page writes the commit into the text of GitHub's form, so it shows
        when the tag ended up somewhere else. What counts is the text as it was when somebody pressed.
        """
        pressed = self.event()["release"]
        there = self.github.get(f"releases/{int(pressed['id'])}", gone=True)
        if not there or there["tag_name"] != tag or there["draft"]:
            raise No("This release is no longer on GitHub.")
        if there["prerelease"]:
            raise No("It is marked as a pre-release, so it does not go live.")
        meant = SAYS_ITS_COMMIT.search((pressed.get("body") or "").replace("\r", ""))
        if meant and meant.group(1) != commit:
            raise No(f"Its text says that it has the commit {meant.group(1)[:7]}, but it has {commit[:7]}. "
                     "So this is not the version that was meant. Make the next release, from the link on your page.")

    def made(self):
        """The numbers of all releases that anybody made. Tags say so: there is no release without one."""
        there = self.github.rows(f"git/matching-refs/tags/{quoted(self.numbers.front)}")
        numbers = [self.numbers.read(tag["ref"][len("refs/tags/"):]) for tag in there]
        return [number for number in numbers if number]

    def allowed(self):
        """What has to hold each time that something goes live. Gives the tag, its number and its commit."""
        self.who()
        tag, number, commit = self.version()
        self.published(tag, commit)
        base, top = self.base()
        if self.compared(top, commit) not in ("behind", "identical"):
            raise No(f"The commit {commit[:7]} is not on {base}. Only what is there can go live.")
        made = self.made()
        if number not in made:
            raise CannotLook("GitHub did not give me the whole list of releases.")
        if max(made) > number:
            raise No(f"{self.numbers.name(max(made))} was made after this one, so this one stays out. "
                     f"To go back to {self.numbers.name(number)}, make the next release from its commit.")
        return tag, number, commit

    # What is live

    def ours(self, message):
        """The tag and the commit that a commit of the live branch names. None if it is not from a release."""
        fits = ON_THE_LIVE_BRANCH.fullmatch(message.replace("\r", ""))
        return fits.groups() if fits and self.numbers.read(fits.group(1)) else None

    def live(self):
        """What the newest commit of the live branch says. None: no such branch is there yet, or in the settings."""
        there = self.github.get(f"git/ref/heads/{quoted(self.branch)}", gone=True) if self.branch else None
        if not there:
            return None
        head = there["object"]["sha"]
        entry = self.github.get(f"git/commits/{head}")
        if not self.ours(entry["message"]):
            raise No(f"I can't tell which version is live: the newest commit of {self.branch} is not from a release. "
                     "If this branch was there before the first release, give the live branch another name in the "
                     "settings.")
        tag, commit = self.ours(entry["message"])
        number = self.numbers.read(tag)
        return {"head": head, "tree": entry["tree"]["sha"], "tag": tag, "number": number, "commit": commit,
                "name": self.numbers.name(number)}

    def was_live(self, live):
        """Every release that was live, as (tag, commit), the newest first. That is the one that is live now."""
        out = []
        for page in range(1, 11) if live else []:
            there = self.github.rows(f"commits?sha={live['head']}&per_page={AT_ONCE}&page={page}")
            found = [self.ours(entry["commit"]["message"]) for entry in there]
            out += found[:found.index(None)] if None in found else found
            if None in found or len(there) < AT_ONCE:
                break
        if live and out[:1] != [(live["tag"], live["commit"])]:
            raise CannotLook("GitHub did not give me the list of what was live.")
        return out

    def running(self):
        """The tag that is live. A project without a live branch has only its tags to go by."""
        live = self.live()
        if live:
            return live["tag"]
        made = [] if self.branch else self.made()
        if not made:
            raise No("No release is live yet.")
        return self.numbers.tag(max(made))

    def base(self):
        """The main branch and its newest commit. It is asked for by its full name, so no tag can take its place."""
        name = self.github.get("")["default_branch"]
        return name, self.github.get(f"commits/heads/{quoted(name)}")["sha"]

    def compared(self, one, other):
        """How the other commit stands to the first: identical, behind, ahead or diverged."""
        return self.github.get(f"compare/{one}...{other}?per_page=1")["status"]

    # May it?

    def may(self):
        if self.env.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
            return self.may_run_on_time()
        if self.env.get("GITHUB_EVENT_NAME") != "release":
            raise No("What is live changes by a release only.")
        tag, number, commit = self.allowed()
        live = self.live()
        way = self.compared(live["commit"], commit) if live else "ahead"
        if way not in ("ahead", "behind", "identical"):
            raise No(f"This version and {live['name']}, which is live, each have something that the other lacks. "
                     "So I can't tell which one is newer.")
        earlier = [old for old, there in self.was_live(live) if there == commit]
        if earlier:
            say(f"This version was live before, as {earlier[-1]}. So nobody has to look at its checks again.", self.env)
        else:
            self.checked(commit)
        back = way != "ahead"
        give("tag", tag, self.env)
        give("number", self.numbers.text(number), self.env)
        give("name", self.numbers.name(number), self.env)
        give("back", "true" if back else "false", self.env)
        give("stays", ", ".join(self.database_steps(commit, live["commit"])) if back else "", self.env)
        say(f"**Yes, {self.numbers.name(number)} may go live.** Its commit is {commit[:7]}." + (
            " It is not newer than what is live, so the database stays as it is." if back else ""), self.env)

    def may_run_on_time(self):
        """A timed job: only at the version that is live. So no old copy of it runs, and none from a branch."""
        self.who(STARTER)
        tag, number, _ = self.version()
        live = self.running()
        if tag != live:
            raise No(f"{tag} is not live now, {live} is. This job runs only at the version that is live. If it can't "
                     f"wait for its next time, start it by hand on the page of this job, at the tag {live}.")
        say(f"**Yes, this may run.** {self.numbers.name(number)} is live.", self.env)

    def checked(self, commit):
        """Waits until the checks of this commit have ended. Every one that the settings name must have passed.

        On main, or, if it ran only before the merge, in the pull request that became this commit.
        """
        names = self.rules["checks"]
        if not names:
            raise No("The settings name no check. So nobody can say whether this version is good.")
        made = moment(self.github.get(f"git/commits/{commit}")["committer"]["date"])
        young = self.now() - made < datetime.timedelta(minutes=15)
        before = [pull["head"]["sha"] for pull in self.github.all(f"commits/{commit}/pulls")
                  if pull.get("merged_at") and pull.get("merge_commit_sha") == commit][:1]
        for turn in range(30):
            if turn:
                self.sleep(60)
            stand = named_checks(self.github, runs_of(self.github, commit, ("push",)), names)
            absent = [name for name in names if stand[name] == "absent"]
            for change in before if absent else []:
                there = runs_of(self.github, change, ("pull_request", "push"))
                stand.update(named_checks(self.github, there, absent))
            bad = [name for name in names if stand[name] == "bad"]
            absent = [name for name in names if stand[name] == "absent"]
            if bad:
                raise No(f"Not every check of {commit[:7]} is green: {listed(map(code, bad))}.")
            if absent and not (young and turn < 5):
                raise No(f"This never ran for {commit[:7]}, or it was skipped: {listed(map(code, absent))}.")
            if all(stand[name] == "good" for name in names):
                return
        raise No(f"The checks of {commit[:7]} are still running after half an hour.")

    def database_steps(self, old, new):
        """The steps in the project's database folder that the version which is live has, and this older one lacks."""
        if not self.rules["database"] or old == new:
            return []
        there = self.github.get(f"compare/{old}...{new}?per_page=1").get("files") or []
        front = self.rules["database"] + "/"
        names = [plain(file["filename"][len(front):], 80) for file in there if file["filename"].startswith(front)]
        return names[:8] + ([f"and {len(names) - 8} more"] if len(names) > 8 else [])

    # Put it there

    def set(self):
        if not self.branch:
            return say("This project has no live branch, so there is nothing to change.", self.env)
        tag, number, commit = self.allowed()
        name, tree, said = self.numbers.name(number), self.files_of(commit), ""
        for _ in range(3):
            live = self.live()
            if live and live["number"] > number:
                raise No(f"{live['name']} is live already, and it is newer than this one.")
            if live and live["tag"] == tag and live["tree"] == tree:
                give("commit", live["head"], self.env)
                return say(f"{name} is on {self.branch} already.", self.env)
            new = self.commit_for(tag, name, commit, tree, live)
            try:
                if live:
                    self.github.send("PATCH", f"git/refs/heads/{quoted(self.branch)}", {"sha": new, "force": False})
                else:
                    self.github.send("POST", "git/refs", {"ref": f"refs/heads/{self.branch}", "sha": new})
            except Refused as why:
                said = why
                self.sleep(10)           # perhaps the branch moved in between, so look again
                continue
            for _ in range(3):
                if self.github.get(f"git/ref/heads/{quoted(self.branch)}")["object"]["sha"] == new:
                    give("commit", new, self.env)
                    return say(f"**{name} is on {self.branch} now**, as {new[:7]}.", self.env)
                self.sleep(5)
            raise No(f"I changed {self.branch}, and now it stands somewhere else. Somebody else changes it, too.")
        raise No(f"The helper could not change {self.branch}. Does the rule for this branch let the helper through? "
                 f"{said}")

    def files_of(self, commit):
        """The files of the release. Only .github/workflows is left out.

        So the live branch starts no jobs, nobody can start one there, and the helper needs no right to change jobs:
        whoever lacks that right may not add, change or remove a job file on any branch.
        """
        top = self.folder(self.github.get(f"git/commits/{commit}")["tree"]["sha"])
        out = []
        for entry in top:
            if entry["path"] == ".github" and entry["type"] == "tree":
                inside = [one for one in self.folder(entry["sha"]) if one["path"] != "workflows"]
                if inside:
                    out.append(dict(entry, sha=self.make_folder(inside)))
            else:
                out.append(entry)
        return self.make_folder(out)

    def folder(self, name):
        there = self.github.get(f"git/trees/{name}")
        if there.get("truncated"):
            raise CannotLook("GitHub did not give me all the files of this version.")
        return [{part: entry[part] for part in ("path", "mode", "type", "sha")} for entry in there["tree"]]

    def make_folder(self, entries):
        return self.github.send("POST", "git/trees", {"tree": entries})["sha"]

    def commit_for(self, tag, name, commit, tree, live):
        """A commit on top of what is live. The one who pressed is its author: some hosts build only the owner's.

        The first one has no parent. So the live branch and main have no commit in common, and GitHub can't merge a
        pull request into the live branch, by mistake or on purpose.
        """
        text = (f"{name}\n\nThe files of {tag}, without the jobs in .github/workflows. The run that put them here:\n"
                f"{self.run_page()}\n\nTag: {tag}\nCommit: {commit}\n")
        body = {"message": text, "tree": tree, "parents": [live["head"]] if live else []}
        helper = self.env.get("HELPER") or ""
        if re.fullmatch(r"[a-z0-9-]{1,60}", helper):
            who, bot = self.env["GITHUB_ACTOR"], f"{helper}[bot]"
            body["author"] = {"name": who, "email": self.address(who)}
            body["committer"] = {"name": bot, "email": self.address(bot)}
        return self.github.send("POST", "git/commits", body)["sha"]

    def address(self, name):
        """GitHub's own address for an account. It shows whose commit it is, and it is no real mail address."""
        number = (self.github.get(f"/users/{quoted(name)}", gone=True) or {}).get("id")
        return (f"{number}+" if number else "") + f"{name}@users.noreply.github.com"

    def run_page(self):
        return f"{self.page}/actions/runs/{int(self.env.get('GITHUB_RUN_ID') or 0)}"

    # Look

    def look(self):
        """The host first, then the addresses. They may still answer with the old version, so it says what it saw."""
        _, number, _ = self.version()
        commit = self.env.get("LIVE_COMMIT") or ""
        how, who = self.host(commit) if COMMIT.fullmatch(commit) else ("none", "")
        said = {"built": "The hosting service has taken it over.",
                "silent": "The hosting service tells GitHub nothing, so I can't see whether it shows this version yet.",
                "none": "",
                "failed": f"{who} says that it did not work. People may still see the version before.",
                "waits": f"{who} was not done after 20 minutes. Look there."}[how]
        bad, good = how in ("failed", "waits"), []
        for line in (self.env.get("ADDRESSES") or "").splitlines():
            if not line.strip():
                continue
            want, _, address = line.strip().partition(" ")
            address = address.strip().replace("{number}", self.numbers.text(number))
            if not want.isdigit() or not address.startswith("https://"):
                raise No(f"{code(line)} in release.yml is not like: 200 https://example.com/")
            numbers = self.answers(address, int(want))
            if int(want) in numbers:
                good.append(address)
            else:
                bad = True
                said += f" {address} answered {listed(map(str, numbers)) if numbers else 'nothing'}, not {want}."
        said += f" {listed(good)} {'answers' if len(good) == 1 else 'answer'} as it should." if good else ""
        said = said.strip() or "Nobody looked whether it answers: release.yml names no address."
        give("says", said, self.env)
        if bad:
            raise No(said)
        say(f"{self.numbers.name(number)}: {said}", self.env)

    def answers(self, address, want):
        for turn in range(6):
            if turn:
                self.sleep(10)
            numbers = self.knock(address)
            if want in numbers:
                break
        return numbers

    def host(self, commit):
        """What the hosting service told GitHub about this commit, and who said it. GitHub's own jobs don't count."""
        busy = []
        for turn in range(40):
            if turn:
                self.sleep(30)
            said = [(status["context"], status["state"])
                    for status in self.github.all(f"commits/{commit}/status", key="statuses")]
            for run in self.github.all(f"commits/{commit}/check-runs?filter=latest", key="check_runs"):
                if (run.get("app") or {}).get("slug") not in OF_GITHUB:
                    said.append((run["name"], run["conclusion"] if run["status"] == "completed" else "pending"))
            for one in self.github.all(f"deployments?sha={commit}"):
                newest = self.github.rows(f"deployments/{int(one['id'])}/statuses?per_page=1")
                said.append((one["environment"], newest[0]["state"] if newest else "pending"))
            said = [(plain(who, 60), how) for who, how in said if how not in NOTHING]
            wrong = [who for who, how in said if how in WRONG]
            busy = [who for who, how in said if how != "success"]
            if wrong:
                return "failed", listed(dict.fromkeys(wrong))
            if said and not busy and turn >= 2:      # a minute, because a slow one may only just have begun
                return "built", ""
            if not said and turn >= 6:
                return "silent", ""
        return "waits", listed(dict.fromkeys(busy)) if busy else "The hosting service"

    # Tell

    def tell(self):
        """A result that is there already stays, if somebody who may not press only started the run again."""
        first = (self.env.get("GITHUB_RUN_ATTEMPT") or "1") == "1"
        if not first and not same(self.env.get("GITHUB_TRIGGERING_ACTOR"), self.rules["people"]):
            return say("I write nothing: somebody who may not make a release only started this run again.", self.env)
        number = int(self.event()["release"]["id"])
        there = self.github.get(f"releases/{number}", gone=True)
        if not there:
            return say("This release is no longer on GitHub, so there is nothing to write into.", self.env)
        text = self.how_it_went(there["tag_name"])
        say(text, self.env)
        old = re.sub(re.escape(FROM) + ".*?" + re.escape(TO), "", there.get("body") or "", flags=re.S).rstrip()
        new, said = {"body": f"{old}\n\n{FROM}\n---\n{text}\n{TO}".strip()}, ""
        # GitHub lets a job write into a release only if its commit has the same jobs as main. When it goes back, it
        # often has not. What GitHub looks at is the place that a new tag would be made from. This tag is there
        # already, so naming main as that place changes nothing else.
        for more in ({}, {"target_commitish": self.base()[0]}):
            try:
                self.github.send("PATCH", f"releases/{number}", dict(new, **more))
                return
            except Refused as why:
                said = why
        raise No(f"GitHub did not let me write this into the release's text. {said}")

    def how_it_went(self, tag):
        needs = json.loads(self.env.get("NEEDS") or "{}")
        went = {job: (entry or {}).get("result") for job, entry in needs.items()}
        answers = {job: (entry or {}).get("outputs") or {} for job, entry in needs.items()}
        why = {job: plain(given["why"], 900) for job, given in answers.items() if given.get("why")}
        number, live, unclear = self.numbers.read(tag), None, ""
        try:
            live = self.live()
        except No as problem:
            unclear = str(problem)
        name = self.numbers.name(number) if number else plain(tag)
        here = live["tag"] == tag if live else not self.branch and went.get("own") == "success"
        back = answers.get("may", {}).get("back") == "true"
        seen = plain(answers.get("look", {}).get("says") or "Nobody looked whether it answers.", 900)
        stopped = [job for job in ("own", "live") if went.get(job) in ("failure", "cancelled")]
        problem = why.get("own") or why.get("live") or {
            "own": "The project's own steps stopped in the middle. What they had done before that stays, in the "
                   "database, too.",
            "live": "The helper could not begin. Is its key still in the place \"live\", under Settings, Environments?",
            "": ""}[(stopped or [""])[0]]
        if unclear:
            state, more = f"Nobody can tell whether {name} is live", unclear
        elif here and why.get("may"):
            state, more = f"{name} is live", f"This time nothing was changed. {why['may']}"
        elif here and (problem or went.get("look") in ("failure", "cancelled")):
            state, more = f"{name} is out, but something is wrong with it", problem or seen
        elif here:
            state, more = f"{name} is live", seen
        else:
            state, more = f"{name} is not live", why.get("may") or problem or "It stopped on the way."
        now = self.now()
        lines = [f"**{state}** ({now.day} {now:%B %Y, %H:%M} UTC). {more}"]
        if live and not here:
            lines.append(f"What people see is {live['name']}.")
        if here and back:
            stays = plain(answers["may"].get("stays") or "", 900)
            lines.append("The database stayed as it was." + (
                f" It has steps that this version does not know: {stays}." if stays else ""))
        lines.append(f"[What happened, step by step]({self.run_page()})")
        lines += self.way_back(live) if here and live and not back else []
        return "\n\n".join(lines)

    def way_back(self, live):
        """The link that goes back to the version before this one. It only opens GitHub's form: a person presses."""
        before = next((one for one in self.was_live(live) if one[1] != live["commit"]), None)
        if not before:
            return []
        newest = max(self.made() + [live["number"]])
        following = newest[:-1] + (newest[-1] + 1,)
        old = self.numbers.name(self.numbers.read(before[0]))
        words = {"tag": self.numbers.tag(following), "target": before[1],
                 "title": f"{self.numbers.name(following)}: back to {old}",
                 "body": f"Back to {old}. The database stays as it is.\n\nCommit: {before[1]}"}
        link = f"{self.page}/releases/new?" + urllib.parse.urlencode(words, quote_via=urllib.parse.quote)
        return [f"Something wrong with it? [Go back to {old}]({link}): the link opens a form, and there you press "
                "\"Publish release\"."]

    # The timed jobs

    def start(self):
        """`TIMED` has a line for each job: its time, and its file. `NOW` is the time that started this run."""
        now, files = " ".join((self.env.get("NOW") or "").split()), []
        for line in (self.env.get("TIMED") or "").splitlines():
            fits = TIMED.fullmatch(line.strip())
            if line.strip() and not fits:
                raise No(f"{code(line)} in on-time.yml is not like: 17 3 * * *  backup.yml")
            if fits and " ".join(fits.group(1).split()) == now:
                files.append(fits.group(2))
        if not files:
            raise No(f"No job stands beside the time {code(now)} in on-time.yml.")
        tag, bad = self.running(), []
        for file in files:
            try:
                # With refs/tags/ in front, a branch of the same name can't take its place.
                self.github.send("POST", f"actions/workflows/{file}/dispatches", {"ref": f"refs/tags/{tag}"}, tries=1)
                say(f"Started {file} at {tag}.", self.env)
            except CannotLook as why:
                bad.append(f"{file}: {why}")
        if bad:
            raise No(f"GitHub did not start every job at {tag}. " + " ".join(bad))


def main(words, env=os.environ, run=subprocess.run, sleep=time.sleep, now=None, knock=knock, rules=None):
    if len(words) != 1 or words[0] not in COMMANDS:
        print(__doc__)
        return 2
    now = now or (lambda: datetime.datetime.now(datetime.timezone.utc))
    try:
        github = GitHub(env.get("GITHUB_REPOSITORY"), run, sleep)
        getattr(Release(github, env, rules or settings(), now, sleep, knock), words[0])()
        return 0
    except No as why:
        text = str(why)
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError) as why:
        text = f"GitHub's answer looks different from what I know ({type(why).__name__}). That is never a yes."
    say(text if words[0] in ("look", "tell") else f"**No.** {text}", env)
    give("why", text, env)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
