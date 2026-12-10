"""Locked, atomic writer for factory/board.json.

Usage: board.py <subcommand> ...
  init                              create factory/ files, refresh dashboard.html
  new "<title>" [--max-round N]     append a job, print its id
  next [--max-round N]              turn the first unchecked backlog item into a job
  set <id> key=value [...]          set (dotted) keys on a job
  round <id> <key> [...]            archive reviews, bump round, start a review round
  get <id>                          print a job as JSON (no lock)
"""

import argparse
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

LOCK_TIMEOUT, STALE_AFTER = 10, 30
BACKLOG_TEMPLATE = (
    "# Backlog\n\nOne feature per line. "
    "`/factory next` runs the first unchecked item.\n\n"
)
TASK_RE = re.compile(r"^(\s*)- \[ \] (.+?)\s*$")


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(2)


def find_dirs():
    def git(*args):
        return subprocess.run(
            ["git", "rev-parse"] + list(args),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    r = git("--path-format=absolute", "--git-dir", "--git-common-dir")
    if r.returncode != 0:
        die("board.py: not inside a git repository")
    git_dir, common = (os.path.abspath(p) for p in r.stdout.splitlines()[:2])
    if os.path.normcase(git_dir) == os.path.normcase(common):
        # plain repo or submodule: the common dir's parent would be wrong
        top = git("--show-toplevel")
        if top.returncode != 0:
            die("board.py: not inside a git working tree")
        root = os.path.abspath(top.stdout.strip())
    else:
        root = os.path.dirname(common)
    return root, common, os.path.join(root, "factory")


@contextlib.contextmanager
def locked(fdir):
    path = os.path.join(fdir, ".board.lock")
    os.makedirs(fdir, exist_ok=True)
    deadline = time.time() + LOCK_TIMEOUT
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except (FileExistsError, PermissionError):  # Windows: delete pending
            try:
                if time.time() - os.path.getmtime(path) > STALE_AFTER:
                    os.remove(path)
                    continue
            except OSError:
                continue  # lock vanished or is being removed; retry
            if time.time() > deadline:
                die("board.py: timed out waiting for board lock")
            time.sleep(0.05)
    try:
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        yield
    finally:
        with contextlib.suppress(OSError):
            os.remove(path)


def read_board(fdir, root):
    try:
        with open(os.path.join(fdir, "board.json"), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"project": os.path.basename(root), "jobs": []}


def write_board(fdir, board):
    atomic_write(os.path.join(fdir, "board.json"), json.dumps(board, indent=2))


def atomic_write(path, text):
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    for attempt in range(100):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 99:
                raise
            time.sleep(0.05)


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slugify(title):
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40].rstrip("-")
    return slug or "job"


def add_job(board, fdir, title, max_round):
    jobs_dir = os.path.join(fdir, "jobs")
    names = [j["id"] for j in board["jobs"]]
    if os.path.isdir(jobs_dir):
        names += os.listdir(jobs_dir)
    nums = [int(m.group(1)) for m in (re.match(r"(\d{3})", n) for n in names) if m]
    job_id = "%03d-%s" % (max(nums, default=0) + 1, slugify(title))
    board["jobs"].append(
        {
            "id": job_id,
            "title": title,
            "branch": "factory/" + job_id,
            "worktree": ".worktrees/" + job_id,
            "stage": "spec",
            "round": 0,
            "max_round": max_round,
            "reviews": {},
            "history": [],
            "decision": None,
            "note": "",
            "builder": "",
            "updated": now(),
        }
    )
    os.makedirs(os.path.join(jobs_dir, job_id), exist_ok=True)
    return job_id


def find_job(board, job_id):
    for job in board["jobs"]:
        if job["id"] == job_id:
            return job
    die("board.py: unknown job " + job_id)


def coerce(value):
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    return None if value == "null" else value


def cmd_init(args, root, common, fdir):
    os.makedirs(os.path.join(fdir, "jobs"), exist_ok=True)
    with locked(fdir):
        if not os.path.exists(os.path.join(fdir, "board.json")):
            write_board(fdir, read_board(fdir, root))
    backlog = os.path.join(fdir, "backlog.md")
    if not os.path.exists(backlog):
        with open(backlog, "w", encoding="utf-8", newline="\n") as f:
            f.write(BACKLOG_TEMPLATE)
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard.html")
    if os.path.isfile(src):
        shutil.copyfile(src, os.path.join(fdir, "dashboard.html"))
    else:
        print(
            "board.py: warning: dashboard.html not found next to board.py",
            file=sys.stderr,
        )
    exclude = os.path.join(common, "info", "exclude")
    os.makedirs(os.path.dirname(exclude), exist_ok=True)
    text = ""
    if os.path.exists(exclude):
        with open(exclude, encoding="utf-8", newline="") as f:
            text = f.read()
    missing = [p for p in ("/factory/", "/.worktrees/") if p not in text.splitlines()]
    if missing:
        sep = "\n" if text and not text.endswith("\n") else ""
        with open(exclude, "a", encoding="utf-8", newline="\n") as f:
            f.write(sep + "".join(p + "\n" for p in missing))
    print(fdir)


def cmd_new(args, root, common, fdir):
    with locked(fdir):
        board = read_board(fdir, root)
        job_id = add_job(board, fdir, args.title, args.max_round)
        write_board(fdir, board)
    print(job_id)


def cmd_next(args, root, common, fdir):
    backlog = os.path.join(fdir, "backlog.md")
    with locked(fdir):
        try:
            with open(backlog, encoding="utf-8", newline="") as f:
                lines = f.read().splitlines(keepends=True)
        except FileNotFoundError:
            lines = []
        for i, line in enumerate(lines):
            m = TASK_RE.match(line.rstrip("\r\n"))
            if m:
                break
        else:
            print("empty")
            return
        board = read_board(fdir, root)
        job_id = add_job(board, fdir, m.group(2), args.max_round)
        write_board(fdir, board)
        eol = line[len(line.rstrip("\r\n")) :]
        lines[i] = "%s- [x] %s → %s%s" % (m.group(1), m.group(2), job_id, eol)
        atomic_write(backlog, "".join(lines))
    print("%s\t%s" % (job_id, m.group(2)))


def cmd_set(args, root, common, fdir):
    with locked(fdir):
        board = read_board(fdir, root)
        job = find_job(board, args.id)
        for pair in args.pairs:
            key, sep, value = pair.partition("=")
            if not sep or not key:
                die("board.py: expected key=value, got " + pair)
            if key == "id":
                die("board.py: refusing to change id")
            *parents, leaf = key.split(".")
            target = job
            for p in parents:
                if not isinstance(target.get(p), dict):
                    target[p] = {}
                target = target[p]
            target[leaf] = coerce(value)
        job["updated"] = now()
        write_board(fdir, board)


def cmd_round(args, root, common, fdir):
    with locked(fdir):
        board = read_board(fdir, root)
        job = find_job(board, args.id)
        if job["round"] > 0 and job["reviews"]:
            job["history"].append({"round": job["round"], "reviews": job["reviews"]})
        job["round"] += 1
        job["reviews"] = {k: "pending" for k in args.keys}
        job["stage"] = "review"
        job["updated"] = now()
        write_board(fdir, board)
    print(job["round"])


def cmd_get(args, root, common, fdir):
    print(json.dumps(find_job(read_board(fdir, root), args.id), indent=2))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="board.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init").set_defaults(fn=cmd_init)
    p = sub.add_parser("new")
    p.add_argument("title")
    p.set_defaults(fn=cmd_new)
    p = sub.add_parser("next")
    p.set_defaults(fn=cmd_next)
    for p in sub.choices["new"], p:
        p.add_argument("--max-round", type=int, default=2)
    p = sub.add_parser("set")
    p.add_argument("id")
    p.add_argument("pairs", nargs="+")
    p.set_defaults(fn=cmd_set)
    p = sub.add_parser("round")
    p.add_argument("id")
    p.add_argument("keys", nargs="+")
    p.set_defaults(fn=cmd_round)
    p = sub.add_parser("get")
    p.add_argument("id")
    p.set_defaults(fn=cmd_get)
    args = ap.parse_args()
    args.fn(args, *find_dirs())


if __name__ == "__main__":
    main()
