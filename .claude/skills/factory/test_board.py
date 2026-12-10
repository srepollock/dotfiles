import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.join(HERE, "board.py")


def git(cwd, *args):
    subprocess.run(["git"] + list(args), cwd=cwd, check=True, capture_output=True)


class BoardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.repo = os.path.realpath(os.path.join(self.tmp, "myrepo"))
        os.mkdir(self.repo)
        git(self.repo, "init", "-b", "main")
        git(self.repo, "config", "user.name", "T")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "commit", "--allow-empty", "-m", "init")
        self.factory = os.path.join(self.repo, "factory")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def run_board(self, *args, cwd=None, expect=0):
        r = subprocess.run(
            [sys.executable, BOARD] + list(args),
            cwd=cwd or self.repo,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(r.returncode, expect, r.stdout + r.stderr)
        return r.stdout.strip()

    def board(self):
        with open(os.path.join(self.factory, "board.json"), encoding="utf-8") as f:
            return json.load(f)

    def job(self, i=0):
        return self.board()["jobs"][i]

    def test_init_idempotent(self):
        self.run_board("init")
        out = self.run_board("init")
        self.assertEqual(os.path.normcase(out), os.path.normcase(self.factory))
        self.assertTrue(os.path.isdir(os.path.join(self.factory, "jobs")))
        self.assertEqual(self.board(), {"project": "myrepo", "jobs": []})
        with open(
            os.path.join(self.factory, "backlog.md"), encoding="utf-8", newline=""
        ) as f:
            self.assertEqual(
                f.read(),
                "# Backlog\n\nOne feature per line. "
                "`/factory next` runs the first unchecked item.\n\n",
            )
        self.assertTrue(os.path.isfile(os.path.join(self.factory, "dashboard.html")))
        with open(
            os.path.join(self.repo, ".git", "info", "exclude"), encoding="utf-8"
        ) as f:
            lines = f.read().splitlines()
        self.assertEqual(lines.count("/factory/"), 1)
        self.assertEqual(lines.count("/.worktrees/"), 1)

    def test_exclude_is_anchored(self):
        nested = os.path.join(self.repo, "src", "factory")
        os.makedirs(nested)
        with open(os.path.join(nested, "x.py"), "w") as f:
            f.write("x = 1\n")
        self.run_board("init")
        r = subprocess.run(["git", "check-ignore", "src/factory/x.py"], cwd=self.repo)
        self.assertEqual(r.returncode, 1)  # 1 == not ignored
        r = subprocess.run(["git", "check-ignore", "factory/board.json"], cwd=self.repo)
        self.assertEqual(r.returncode, 0)

    def test_submodule_root(self):
        sub = os.path.join(self.tmp, "subsrc")
        os.mkdir(sub)
        git(sub, "init", "-b", "main")
        git(sub, "config", "user.name", "T")
        git(sub, "config", "user.email", "t@example.com")
        git(sub, "commit", "--allow-empty", "-m", "init")
        git(
            self.repo,
            "-c",
            "protocol.file.allow=always",
            "submodule",
            "add",
            sub,
            "child",
        )
        child = os.path.join(self.repo, "child")
        self.assertEqual(self.run_board("new", "In sub", cwd=child), "001-in-sub")
        self.assertTrue(os.path.isfile(os.path.join(child, "factory", "board.json")))
        self.assertFalse(
            os.path.exists(os.path.join(self.repo, ".git", "modules", "factory"))
        )
        self.assertFalse(os.path.exists(os.path.join(self.repo, "factory")))

    def test_new_ids_slugs_defaults(self):
        self.assertEqual(self.run_board("new", "Rate limiting"), "001-rate-limiting")
        self.assertEqual(
            self.run_board("new", "  --Hello,   World!! "), "002-hello-world"
        )
        long_id = self.run_board("new", "a" * 39 + " bbbb")
        self.assertEqual(long_id, "003-" + "a" * 39)
        self.assertEqual(self.run_board("new", "!!!"), "004-job")
        self.assertEqual(self.run_board("new", "X", "--max-round", "5"), "005-x")
        j = self.job(0)
        self.assertEqual(j["branch"], "factory/001-rate-limiting")
        self.assertEqual(j["worktree"], ".worktrees/001-rate-limiting")
        self.assertEqual((j["stage"], j["round"], j["max_round"]), ("spec", 0, 2))
        self.assertEqual((j["reviews"], j["history"], j["decision"]), ({}, [], None))
        self.assertEqual((j["note"], j["builder"]), ("", ""))
        self.assertRegex(j["updated"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(self.job(4)["max_round"], 5)
        self.assertTrue(
            os.path.isdir(os.path.join(self.factory, "jobs", "001-rate-limiting"))
        )

    def test_id_counts_existing_dirs(self):
        os.makedirs(os.path.join(self.factory, "jobs", "007-x"))
        self.assertEqual(self.run_board("new", "Next one"), "008-next-one")

    def test_next(self):
        os.makedirs(self.factory)
        backlog = os.path.join(self.factory, "backlog.md")
        with open(backlog, "w", encoding="utf-8", newline="\n") as f:
            f.write(
                "# Backlog\n- [x] done thing \u2192 000-old\n  - [ ] Caf\u00e9 menu\n- [ ] Second\n"
            )
        self.assertEqual(self.run_board("next"), "001-caf-menu\tCaf\u00e9 menu")
        with open(backlog, encoding="utf-8", newline="") as f:
            text = f.read()
        self.assertIn("  - [x] Caf\u00e9 menu \u2192 001-caf-menu\n", text)
        self.assertIn("- [ ] Second\n", text)
        self.assertEqual(self.run_board("next").split("\t")[0], "002-second")
        self.assertEqual(self.run_board("next"), "empty")
        self.assertEqual(len(self.board()["jobs"]), 2)

    def test_set(self):
        jid = self.run_board("new", "T")
        self.assertEqual(
            self.run_board(
                "set",
                jid,
                "stage=build",
                "round=3",
                "decision=null",
                "neg=-4",
                "reviews.security=PASS",
                "note=a b=c d",
                "builder=007x",
            ),
            "",
        )
        j = self.job()
        self.assertEqual(
            (j["stage"], j["round"], j["decision"], j["neg"]), ("build", 3, None, -4)
        )
        self.assertEqual(j["reviews"], {"security": "PASS"})
        self.assertEqual((j["note"], j["builder"]), ("a b=c d", "007x"))
        self.run_board("set", jid, "a.b.c=1")
        self.assertEqual(self.job()["a"], {"b": {"c": 1}})
        self.run_board("set", "999-nope", "stage=x", expect=2)
        self.run_board("set", jid, "id=zzz", expect=2)
        self.run_board("get", "999-nope", expect=2)
        self.assertEqual(json.loads(self.run_board("get", jid))["id"], jid)

    def test_round(self):
        jid = self.run_board("new", "T")
        self.assertEqual(self.run_board("round", jid, "security", "ux"), "1")
        j = self.job()
        self.assertEqual((j["round"], j["stage"], j["history"]), (1, "review", []))
        self.assertEqual(j["reviews"], {"security": "pending", "ux": "pending"})
        self.run_board("set", jid, "reviews.security=CHANGES", "reviews.ux=PASS")
        self.assertEqual(self.run_board("round", jid, "security"), "2")
        j = self.job()
        self.assertEqual(
            j["history"],
            [{"round": 1, "reviews": {"security": "CHANGES", "ux": "PASS"}}],
        )
        self.assertEqual((j["round"], j["reviews"]), (2, {"security": "pending"}))

    def test_concurrent_new(self):
        procs = [
            subprocess.Popen(
                [
                    sys.executable,
                    "-c",
                    "import subprocess,sys\n"
                    "for i in range(20):\n"
                    "    r = subprocess.run([sys.executable, %r, 'new', 'job %%d' %% i])\n"
                    "    sys.exit(r.returncode) if r.returncode else None\n" % BOARD,
                ],
                cwd=self.repo,
                stdout=subprocess.DEVNULL,
            )
            for _ in range(2)
        ]
        for p in procs:
            self.assertEqual(p.wait(), 0)
        ids = [j["id"] for j in self.board()["jobs"]]
        self.assertEqual(len(ids), 40)
        self.assertEqual(len(set(ids)), 40)

    def test_stale_lock_broken(self):
        os.makedirs(self.factory)
        lock = os.path.join(self.factory, ".board.lock")
        with open(lock, "w") as f:
            f.write("999999")
        old = os.path.getmtime(lock) - 60
        os.utime(lock, (old, old))
        self.assertEqual(self.run_board("new", "After stale"), "001-after-stale")
        self.assertFalse(os.path.exists(lock))

    def test_not_a_repo(self):
        outside = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, outside, True)
        self.run_board("init", cwd=outside, expect=2)

    def test_linked_worktree_uses_main_root(self):
        wt = os.path.join(self.tmp, "wt")
        git(self.repo, "worktree", "add", wt, "-b", "side")
        self.assertEqual(self.run_board("new", "From wt", cwd=wt), "001-from-wt")
        self.assertTrue(os.path.isfile(os.path.join(self.factory, "board.json")))
        self.assertFalse(os.path.exists(os.path.join(wt, "factory")))
        self.assertEqual(self.board()["project"], "myrepo")


if __name__ == "__main__":
    unittest.main()
