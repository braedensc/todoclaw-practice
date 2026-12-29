"""May a pull request be merged without a person? And if not, why not?

    python3 merge.py may        Looks at the open pull requests and names the oldest one that may be merged now, if any.
    python3 merge.py explain    Writes under a pull request why it stays, and looks after main when one was merged.

.github/workflows/crew-merge.yml runs it, always from the main branch. It reads, and it writes comments. The merge
itself stands in that file, where everybody sees it. GitHub merges only the exact commit that was judged here.

It lets two kinds through, each only if .github/crew/settings.json says so. Only the owner can change that file.

- "updates": a new version of a library, from Dependabot. Every commit is Dependabot's own, only the numbers of npm
  packages change, none jumps to a version that may break something, nothing new runs while it is installed, and all
  come from npm's own list.
- "crew": a change of the crew, if the crew asked for it with the line
      Ready for the helper to merge. This is 1a2b3c4.
  The reviewer and the tester said yes to this very commit. The owner wrote nothing after that line, and no question
  waits for them. The change touches nothing that protects the project, and takes nothing out of the database.

For both: every check is green and done, it fits onto main, and main itself is green. After each merge main's checks run
first. So if two good changes don't get along, it shows on the test site, before the next one comes.

Every doubt holds a pull request back. What can't be looked at is never a yes. A person can always merge it by hand.

Python 3.9 or newer, nothing to install.
"""
import datetime
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from ask import (CannotLook, GitHub, No, Refused, code, give, listed, moment, named_checks, plain,  # noqa: E402
                 quoted, runs_of, same, say, settings)

COMMANDS = ("may", "explain")
DEPENDABOT, OURS = "dependabot[bot]", "github-actions[bot]"
ASK = re.compile(r"Ready for the helper to merge\. This is ([0-9a-f]{7,40})\.")
WORDS = (("reviewer", re.compile(r"(Good to go|Fix first)\. I read ([0-9a-f]{7,40})(?: again)?\.")),
         ("tester", re.compile(r"(Ready|Not yet)\. I tried ([0-9a-f]{7,40})(?: again)?\.")))
YES = ("Good to go", "Ready")
QUESTION = re.compile(r"^\W*question for the owner\b", re.I | re.M)
DECIDED = re.compile(r"^\W*decided:", re.I)
GREEN = ("success", "skipped", "neutral")
ALWAYS_SAFE = (".github/", ".claude/")       # whatever the settings say
# Words with which a step takes something out of the database, or makes it narrower. The last line is for steps that
# are not written in SQL. A name like "deleted_at" or "revokedAt" doesn't count: that is what PAST lets go.
PAST = r"(?!(?-i:(?:pe)?d(?![a-z])|(?:PE)?D(?![A-Za-z])|down))"
TAKES_AWAY = re.compile(rf"(?<![a-z0-9])(?:(?:drop|rename|truncate|delete|revoke|remove){PAST}|"
                        r"alter[^;]{0,2000}?\btype|set\s+not\s+null|"
                        r"modify|change_column|alterfield)|\.alter\(|->change\(", re.I)
PARTS = ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")
RANGE = re.compile(r"(\^|~|)(\d+)\.(\d+)\.(\d+)")
NPM = "https://registry.npmjs.org/"
MARK = re.compile(r"<!-- crew-merge ([0-9a-f]{16}) -->")


class Look:
    """What speaks against one pull request. If all four lists are empty, nothing does."""

    def __init__(self, pull, kind):
        self.number, self.commit, self.title, self.kind = pull["number"], pull["head"]["sha"], pull["title"], kind
        self.no = []             # it stays, and a comment says why
        self.seen = []           # it stays, and the pull request shows why by itself, like a red check
        self.soon = []           # not done yet, and worth a few minutes
        self.later = []          # not done yet, and when it is, this job starts again by itself

    def fine(self):
        return not (self.no or self.seen or self.soon or self.later)

    def only_soon(self):
        return bool(self.soon) and not (self.no or self.seen or self.later)


class Merge:
    def __init__(self, github, env, rules, now, sleep):
        self.github, self.env, self.rules, self.now, self.sleep = github, env, rules, now, sleep
        self.turns = 10          # so many times half a minute, for all pull requests of a run together
        self.main = None

    def file(self):
        return pathlib.Path(self.env["RUNNER_TEMP"]) / "crew-merge.json"

    # May it?

    def may(self):
        looks, blind, chosen, only = [], [], None, self.env.get("ONLY")
        if (self.env.get("CREW_MERGES") or "on").strip().lower() != "on":
            say("Merging is switched off: this project's variable CREW_MERGES is not \"on\". So I looked at nothing.",
                self.env)
            pulls = []
        elif only:
            pulls = [self.github.get(f"pulls/{int(only)}")]
        else:
            pulls = self.github.all("pulls?state=open&sort=created&direction=asc")
        for pull in pulls:
            try:
                look = self.patiently(pull)
            except No as why:
                blind.append(f"#{int(pull['number'])}: {plain(why, 300)}")
                continue
            except (AttributeError, IndexError, KeyError, TypeError, ValueError) as why:
                blind.append(f"#{int(pull['number'])}: an answer that I don't know ({type(why).__name__}).")
                continue
            if look:
                looks.append(look)
                say(self.shown(look), self.env)
                if look.fine():
                    chosen = look
                    break
        if chosen and only and chosen.commit != self.env.get("COMMIT"):
            say("It got a new commit in the meantime. So it is not merged now.", self.env)
            chosen = None
        if pulls and not looks and not blind:
            say("No open pull request is one that I may merge.", self.env)
        left = [{"number": look.number, "kind": look.kind, "no": look.no} for look in looks]
        self.file().write_text(json.dumps(left), encoding="utf-8")
        give("number", chosen.number if chosen else "", self.env)
        give("commit", chosen.commit if chosen else "", self.env)
        if blind:
            say("I could not look at every pull request. " + " ".join(blind), self.env)
            if not chosen:
                raise CannotLook("So none is merged now.")

    def shown(self, look):
        about = f"**#{look.number}** {code(look.title)}"
        if look.fine():
            return f"{about}: may be merged, at {look.commit[:7]}."
        against = look.no + look.seen + look.soon + look.later
        return f"{about} {'stays' if look.no or look.seen else 'waits'}:\n" + "\n".join(f"- {why}" for why in against)

    def patiently(self, pull):
        """Asks again for a few minutes, if only something is missing that ends soon and doesn't start this job."""
        while True:
            look = self.judge(pull)
            if not look or not look.only_soon() or self.turns < 1:
                return look
            self.turns -= 1
            self.sleep(30)

    def judge(self, pull):
        """A Look, or None if it is none of my business: somebody else's, or nobody asked."""
        number, who, merges = pull["number"], pull["user"] or {}, self.rules["merges"]
        if merges["updates"] and who.get("login") == DEPENDABOT and who["type"] == "Bot":
            kind = "update"
        elif merges["crew"] and self.rules["crew"] and same(who.get("login"), [self.rules["crew"]]):
            kind = "crew"
        else:
            return None
        said = self.said(number)
        pull = self.github.get(f"pulls/{number}")
        look = Look(pull, kind)
        ask = self.ask(said, look.commit) if kind == "crew" else None
        if pull["state"] != "open" or kind == "crew" and not ask:
            return None                      # perhaps a person has merged or closed it in the meantime
        self.basics(look, pull)
        if pull["changed_files"] > 2000:
            look.no.append("It changes more files than I can look through.")
            return look
        files = self.github.all(f"pulls/{number}/files")
        if len(files) != pull["changed_files"]:
            raise CannotLook("GitHub did not give me all of its files.")
        self.safety(look, files)
        if kind == "crew":
            self.words(look, said)
            self.owner(look, pull, said, ask)
            self.pushes(look, pull)
            self.database(look, files)
        else:
            self.update(look, pull, said, files)
        self.checks(look)
        look.later += self.main_is_busy()
        return look

    def said(self, number):
        """Everything that anybody wrote under it, the oldest first."""
        out = []
        for path, when in ((f"issues/{number}/comments", "created_at"), (f"pulls/{number}/reviews", "submitted_at"),
                           (f"pulls/{number}/comments", "created_at")):
            for entry in self.github.all(path):
                if not entry.get(when):
                    continue                 # a review that was begun and not sent
                out.append({"who": (entry.get("user") or {}).get("login") or "", "at": moment(entry[when]),
                            "text": (entry.get("body") or "").replace("\r", ""), "state": entry.get("state"),
                            "commit": entry.get("commit_id"), "place": path.split("/")[-1],
                            "edited": when == "created_at" and entry.get("updated_at") != entry[when]})
        return sorted(out, key=lambda entry: entry["at"])

    def ask(self, said, commit):
        """The newest line with which the crew asked for a merge of this very commit."""
        for entry in reversed(said):
            fits = ASK.fullmatch(entry["text"].split("\n")[0].rstrip())
            if fits and commit.startswith(fits.group(1)) and same(entry["who"], [self.rules["crew"]]):
                return entry
        return None

    def basics(self, look, pull):
        base = self.base()
        if pull["draft"]:
            look.no.append("It is still a draft.")
        if pull["base"]["ref"] != base:
            look.no.append(f"It does not go to {base}.")
        if not same((pull["head"]["repo"] or {}).get("full_name"), [self.github.project]):
            look.no.append("Its branch is not in this project.")
        if pull["mergeable"] is None:
            look.soon.append(f"GitHub has not worked out yet whether it fits onto {base}.")
        elif not pull["mergeable"]:
            look.no.append(f"It clashes with {base}. Somebody has to bring the two together first.")
        # The helper may change the live branch, too. If somebody turned this pull request around to it in the last
        # second, GitHub would merge it there. It can't, as long as the two have no commit in common. The first
        # release makes the live branch without a parent, so they have none, unless somebody put one in.
        live = self.rules["live_branch"]
        there = self.github.get(f"git/ref/heads/{quoted(live)}", gone=True) if live else None
        if there:
            try:
                self.github.get(f"compare/{there['object']['sha']}...{look.commit}?per_page=1")
                look.no.append(f"It has commits of the live branch {code(live)} in it. Those never go to {base}.")
            except Refused as why:
                if why.code != 404 or "common ancestor" not in str(why):
                    raise

    def base(self):
        return self.main_now()["branch"]

    def main_now(self):
        """Main's newest commit. It is asked for by its full name, so no tag can take its place."""
        if not self.main:
            branch = self.github.get("")["default_branch"]
            self.main = {**self.github.get(f"commits/heads/{quoted(branch)}"), "branch": branch, "busy": None}
        return self.main

    def safety(self, look, files):
        """What protects the project: its jobs, the rules for the agents, and what the settings add."""
        safe = [name.lower() for name in (*ALWAYS_SAFE, *self.rules["safety_files"])]

        def protects(name):
            """`docs/` means that folder, anywhere. `CLAUDE.md` means each file of that name, or that folder."""
            path = "/" + name.lower()
            return any(f"/{entry.strip('/')}/" in path + "/" for entry in safe)

        found = [name for file in files for name in (file["filename"], file.get("previous_filename"))
                 if name and protects(name)]
        if found:
            look.no.append(f"It changes what protects the project: {self.few(found)}. Only a person merges that.")

    def few(self, names):
        names = [code(name) for name in dict.fromkeys(names)]
        return listed(names[:5] + ([f"{len(names) - 5} more"] if len(names) > 5 else []))

    # A change of the crew

    def words(self, look, said):
        """The newest word of the reviewer and of the tester about this very commit. A no counts wherever it stands."""
        for role, form in WORDS:
            newest = None
            for entry in said:
                fits = form.fullmatch(entry["text"].split("\n")[0].rstrip())
                if not (fits and look.commit.startswith(fits.group(2)) and same(entry["who"], [self.rules["crew"]])):
                    continue
                if fits.group(1) in YES and (entry["edited"] or entry["commit"] not in (None, look.commit)):
                    continue
                newest = fits.group(1), entry
            if not newest:
                look.no.append(f"The {role} has not said yes to its newest commit.")
            elif newest[0] not in YES:
                look.no.append(f"The {role} said \"{newest[0]}\" about its newest commit.")
            elif QUESTION.search(newest[1]["text"]) and not self.decided_after(said, newest[1]["at"]):
                look.no.append(f"A question for the owner stands in the {role}'s words.")

    def decided_after(self, said, when):
        return any(entry["at"] > when and DECIDED.match(entry["text"]) and same(entry["who"], self.rules["people"])
                   for entry in said)

    def owner(self, look, pull, said, ask):
        """Has the owner something to say about it, or to decide?"""
        if ask["edited"]:
            look.no.append("The line that asks for the merge was changed later. The crew has to ask again.")
        if self.now() - ask["at"] > datetime.timedelta(hours=24):
            look.no.append("The crew asked more than a day ago. If it still holds, the crew has to ask again.")
        if QUESTION.search((pull["body"] or "").replace("\r", "")):
            look.no.append("A question for the owner stands in its text.")
        later = [entry["who"] for entry in said if entry["at"] > ask["at"] and same(entry["who"], self.rules["people"])]
        if later:
            look.no.append(f"{listed(dict.fromkeys(later))} wrote something here after the crew asked. "
                           "The crew reads that first, and then it asks again.")
        self.changes_wanted(look, said)

    def changes_wanted(self, look, said):
        newest = {entry["who"]: entry["state"] for entry in said
                  if entry["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED")}
        wanted = [who or "somebody" for who, state in newest.items() if state == "CHANGES_REQUESTED"]
        if wanted:
            look.no.append(f"{listed(wanted)} asked for changes.")

    def pushes(self, look, pull):
        """Who sent the commits. The name inside a commit is whatever its writer typed, so GitHub's own list counts."""
        there = self.github.rows(f"activity?ref=refs/heads/{quoted(pull['head']['ref'])}&per_page=100")
        if not there or there[0]["after"] != look.commit:
            look.soon.append("GitHub does not show yet who sent its newest commit.")
            return
        begun = next((at for at, entry in enumerate(there) if entry["activity_type"] == "branch_creation"), None)
        if begun is None:
            look.no.append("I can't see who sent all of its commits.")
            return
        known = [self.rules["crew"], *self.rules["people"]]
        senders = [(entry["actor"] or {}).get("login") or "somebody" for entry in there[:begun + 1]]
        others = dict.fromkeys(name for name in senders if not same(name, known))
        if others:
            look.no.append(f"Not only the crew sent something to this branch, but also {listed(others)}.")

    def database(self, look, files):
        """The version before must still work with the database, because a way back changes only the code."""
        if not self.rules["database"]:
            return
        front = self.rules["database"] + "/"
        gone, takes = [], {}
        for file in files:
            if not any(name and name.startswith(front) for name in (file["filename"], file.get("previous_filename"))):
                continue
            if file["status"] in ("removed", "renamed"):
                gone.append(file["filename"])
                continue
            text = self.github.get(f"git/blobs/{file['sha']}", raw=True)
            words = [" ".join(word.lower().split()) for word in TAKES_AWAY.findall(text)]
            words = [word if len(word) < 30 else "alter ... type" for word in words]
            if words:
                takes[file["filename"]] = words
        if gone:
            look.no.append(f"It takes away or renames a step of the database: {self.few(gone)}. A person decides that.")
        if takes:
            words = listed(dict.fromkeys(f'"{plain(word)}"' for found in takes.values() for word in found))
            look.no.append(f"It has a step that may take something out of the database: {words} in {self.few(takes)}. "
                           "A way back would not bring that back, so a person decides.")

    # A new version of a library

    def update(self, look, pull, said, files):
        if not pull["head"]["ref"].startswith("dependabot/npm_and_yarn/"):
            look.seen.append("It is no update of an npm package. I can judge only those.")
            return
        remarks = [entry["who"] for entry in said if same(entry["who"], self.rules["people"])
                   and not entry["text"].lower().startswith("@dependabot")]
        if remarks:
            look.no.append(f"{listed(dict.fromkeys(remarks))} wrote something here, so I leave it to them.")
        self.changes_wanted(look, said)
        commits = self.github.all(f"pulls/{look.number}/commits")
        if not commits or len(commits) != pull["commits"]:
            raise CannotLook("GitHub did not give me all of its commits.")
        if not all((entry["author"] or {}).get("login") == DEPENDABOT and entry["commit"]["verification"]["verified"]
                   for entry in commits):
            look.no.append("Not every commit in it is Dependabot's own, so a person has to read it.")
        other = [file["filename"] for file in files if file["status"] != "modified"
                 or file["filename"].split("/")[-1] not in ("package.json", "package-lock.json")]
        if other:
            look.no.append(f"It changes more than versions: {self.few(other)}.")
            return
        old = self.github.get(f"compare/{pull['base']['sha']}...{look.commit}?per_page=1")["merge_base_commit"]["sha"]
        for file in files:
            name = file["filename"]
            before, after = [self.table(name, at) for at in (old, look.commit)]
            problems = (packages if name.endswith("package.json") else locked)(before, after)
            if problems:
                more = f", and {len(problems) - 6} more" if len(problems) > 6 else ""
                look.no.append(f"In {code(name)}: {'; '.join(problems[:6])}{more}.")

    def table(self, name, commit):
        try:
            found = json.loads(self.github.get(f"contents/{quoted(name)}?ref={commit}", raw=True))
        except ValueError:
            found = None
        if not isinstance(found, dict):
            raise CannotLook(f"I can't read {plain(name)}.")
        return found

    # The checks

    def checks(self, look):
        """The named ones must have passed. All others must be done, and none may be red."""
        names, red = self.rules["checks"], look.no if look.kind == "crew" else look.seen
        if not names:
            look.no.append("The settings name no check. So nobody can say whether it is good.")
            return
        runs = self.github.all(f"actions/runs?head_sha={look.commit}", key="workflow_runs")
        stand = named_checks(self.github, [run for run in runs if run["event"] in ("pull_request", "push")], names)
        bad = [name for name in names if stand[name] == "bad"]
        busy = [name for name in names if stand[name] == "running"]
        absent = [name for name in names if stand[name] == "absent"]
        if absent:
            red.append(f"This check never ran for it, or was skipped: {self.few(absent)}.")
        newest = {}
        for run in runs:
            key = (run["workflow_id"], run["event"])
            if run["id"] > newest.get(key, {"id": 0})["id"]:
                newest[key] = run
        for run in newest.values():
            if run["status"] != "completed":
                busy.append(run["name"])
            elif run["conclusion"] not in GREEN:
                bad.append(run["name"])
        outside, slow = {}, []
        for run in self.github.all(f"commits/{look.commit}/check-runs?filter=latest", key="check_runs"):
            key = ((run["app"] or {}).get("slug"), run["name"])
            if key[0] != "github-actions" and run["id"] > outside.get(key, {"id": 0})["id"]:
                outside[key] = run
        for run in outside.values():
            if run["status"] != "completed":
                slow.append(run["name"])
            elif run["conclusion"] not in GREEN:
                bad.append(run["name"])
        for status in self.github.all(f"commits/{look.commit}/status", key="statuses"):
            if status["state"] == "pending":
                slow.append(status["context"])
            elif status["state"] != "success":
                bad.append(status["context"])
        if bad:
            red.append(f"Not green: {self.few(bad)}.")
        if busy:
            look.later.append(f"Still running: {self.few(busy)}.")
        if slow:
            look.soon.append(f"Not done yet: {self.few(slow)}.")

    def main_is_busy(self):
        """While main's own checks run or are red, nothing more goes on top. Their end starts this job again."""
        main = self.main_now()
        if main["busy"] is None:
            runs = runs_of(self.github, main["sha"], ("push",))
            stand = named_checks(self.github, runs, self.rules["checks"])
            red = [name for name, how in stand.items() if how == "bad"]
            young = self.now() - moment(main["commit"]["committer"]["date"]) < datetime.timedelta(minutes=10)
            main["busy"] = []
            if red:
                main["busy"].append(f"{main['branch']} itself is not green: {self.few(red)}. That comes first.")
            elif "running" in stand.values() or young and not runs:
                main["busy"].append(f"The checks on {main['branch']} are not done yet.")
        return main["busy"]

    # Explain

    def explain(self):
        if self.env.get("OUTCOME"):
            return self.after_the_merge(self.env["OUTCOME"], int(self.env["NUMBER"]))
        try:
            looks = json.loads(self.file().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise CannotLook("Nobody left word what was judged. So there is nothing that I could explain.")
        for look in looks:
            if look["no"]:
                self.comment(look["number"], look["no"], "update" if look["kind"] == "update" else "change")

    def after_the_merge(self, outcome, number):
        commit = self.env.get("MERGED")
        if outcome == "moved":
            return say(f"#{number} or the main branch got a new commit while this ran. This starts again when the "
                       "checks of that one are done.", self.env)
        if outcome != "merged":
            pull = self.github.get(f"pulls/{number}")
            if not pull["merged_at"]:
                why = f"GitHub refused to merge it: {plain(self.env.get('SAID') or 'it did not say why', 300)}"
                self.comment(number, [why], "change")
                raise No(why)
            commit = pull["merge_commit_sha"]            # it worked, and only GitHub's answer got lost
        for turn in range(12):
            if turn:
                self.sleep(15)
            if runs_of(self.github, commit, ("push",)):
                return say(f"#{number} is merged, and the checks on main have begun.", self.env)
        raise No(f"#{number} is merged, but no check has begun on main. So nobody sees whether main is still good. Do "
                 "the checks run on a push to main, and did the helper merge it, not GitHub's own key?")

    def comment(self, number, reasons, what):
        """Once for the same reasons, so that nobody gets the same mail twice."""
        mark = hashlib.sha256("\n".join(reasons).encode()).hexdigest()[:16]

        def before():
            found = [MARK.search(entry["body"] or "") for entry in self.github.all(f"issues/{number}/comments")
                     if (entry["user"] or {}).get("login") == OURS]
            return [fits.group(1) for fits in found if fits]

        there = before()
        if there and there[-1] == mark or len(there) > 7:
            return
        text = (f"**I don't merge this {what} by myself.**\n\n" + "\n".join(f"- {why}" for why in reasons)
                + f"\n\nA person can merge it at any time.\n\n<!-- crew-merge {mark} -->")
        try:
            self.github.send("POST", f"issues/{number}/comments", {"body": text}, tries=1)
        except CannotLook:                   # it may have worked, and only the answer got lost
            if before()[-1:] != [mark]:
                raise


def packages(old, new):
    """What is wrong with a package.json: only the numbers of packages that were there may change, and only a little."""
    problems = [f"{code(key)} changes" for key in sorted(set(old) | set(new))
                if key not in PARTS and old.get(key) != new.get(key)]
    for part in PARTS:
        was, now = old.get(part, {}), new.get(part, {})
        if not isinstance(was, dict) or not isinstance(now, dict) or set(was) != set(now):
            problems.append(f"packages come or go under {code(part)}")
            continue
        problems += [f"{code(name)} goes from {code(was[name])} to {code(now[name])}, and that may break something"
                     for name in sorted(was) if was[name] != now[name] and not small_step(was[name], now[name])]
    return problems


def small_step(was, now):
    """Upwards, and by npm's own rule still the same kind: the first number that isn't 0 stays."""
    was, now = [RANGE.fullmatch(text) if isinstance(text, str) else None for text in (was, now)]
    if not was or not now or was.group(1) != now.group(1):
        return False
    old, new = [tuple(int(part) for part in fits.groups()[1:]) for fits in (was, now)]
    fixed = 1 if old[0] else 2 if old[1] else 3
    return new > old and new[:fixed] == old[:fixed]


def locked(old, new):
    """What is wrong with a package-lock.json: what is new or changed there comes from npm, and runs nothing new."""
    was, now = old.get("packages"), new.get("packages")
    same_form = old.get("lockfileVersion") == new.get("lockfileVersion")
    if not isinstance(was, dict) or not isinstance(now, dict) or not same_form:
        return ["its form is not the one that I know"]
    problems = []
    for path in sorted(now):
        entry, before = now[path], was.get(path)
        name = code(path.split("node_modules/")[-1])
        if path == "" or entry == before:
            continue
        if not isinstance(entry, dict) or before is not None and not isinstance(before, dict):
            problems.append(f"{name} can't be read")
            continue
        if "node_modules/" not in path:      # a part of the project itself. Its package.json is judged on its own
            if before is None or any(before.get(key) != entry.get(key) for key in {*before, *entry} - set(PARTS)):
                problems.append(f"the project's own part {name} changes")
            continue
        if entry.get("hasInstallScript") and not (before or {}).get("hasInstallScript"):
            problems.append(f"{name} runs something while it is installed, and did not before")
        if entry.get("inBundle"):
            continue                         # it lies inside another package, and that one is judged
        if not str(entry.get("resolved") or "").startswith(NPM):
            problems.append(f"{name} does not come from npm")
        elif not isinstance(entry.get("integrity"), str) or not entry["integrity"]:
            problems.append(f"{name} has no fingerprint")
    return problems


def main(words, env=os.environ, run=subprocess.run, sleep=time.sleep, now=None, rules=None):
    if len(words) != 1 or words[0] not in COMMANDS:
        print(__doc__)
        return 2
    now = now or (lambda: datetime.datetime.now(datetime.timezone.utc))
    try:
        github = GitHub(env.get("GITHUB_REPOSITORY"), run, sleep)
        getattr(Merge(github, env, rules or settings(), now, sleep), words[0])()
        return 0
    except No as why:
        text = str(why)
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError) as why:
        text = f"GitHub's answer looks different from what I know ({type(why).__name__}). That is never a yes."
    say(f"**No.** {text}", env)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
