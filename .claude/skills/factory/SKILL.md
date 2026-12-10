---
name: factory
description: Run a feature through the software factory: spec, build in a git worktree, four parallel reviews, approval, and merge to the base branch, with a live dashboard. Use only when the user types /factory.
argument-hint: "<feature> | next | approve <job-id> | rework <job-id> <note>"
disable-model-invocation: true
---

# /factory: the orchestrator

This session is now the orchestrator. It runs the loop below for the repo in the current working directory, spawns every agent, and is the only writer of `factory/board.json`. It always writes through `board.py`, never by editing the file. Agents get context from files, not from this conversation, and each agent writes only its own file.

Arguments: `$ARGUMENTS`

## The loop (edit this to change the factory)

```
                   ┌──────────────────┐
                   │     feature      │
                   └─────────┬────────┘
                             ▼
                   ┌──────────────────┐
                   │   spec-writer    │
                   │       opus       │
                   └─────────┬────────┘
                             ▼
                   ┌──────────────────┐
                   │     builder      │◄────────────────────┐
                   │       opus       │                     │
                   └─────────┬────────┘                     │
        ┌─────────────┬──────┴──────┬─────────────┐         │
        ▼             ▼             ▼             ▼         │
  ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐   │
  │  security │ │     ux    │ │ ui design │ │    code   │   │
  │    opus   │ │   sonnet  │ │   sonnet  │ │   sonnet  │   │
  └─────┬─────┘ └─────┬─────┘ └─────┬─────┘ └─────┬─────┘   │
        └─────────────┴──────┬──────┴─────────────┘         │
                             ▼                              │
                   ┌──────────────────┐   any CHANGES:      │
                   │   WAIT FOR ALL   ├─────────────────────┘
                   │   4 reviews in   │   resume builder
                   └─────────┬────────┘   (max 2 rounds)
                             ▼ all PASS
                   ┌──────────────────┐
                   │     approver     │
                   │       opus       │
                   └─┬───────────────┬┘
             APPROVE │               │ ESCALATE
                     ▼               ▼
              ┌─────────────┐ ┌─────────────┐
              │merge to main│ │ needs-human │ ◄── /factory approve
              └─────────────┘ └─────────────┘
```

| Box | Agent (`subagent_type`) | Model | Key | Writes |
|---|---|---|---|---|
| spec-writer | `factory-spec-writer` | opus | | `JOB/spec.md` |
| builder | `factory-builder` | opus | | code on `factory/<id>`, `JOB/build.md` |
| security | `factory-review-security` | opus | security | `ROUND/review-security.md` |
| ux | `factory-review-ux` | sonnet | ux | `ROUND/review-ux.md` |
| ui design | `factory-review-ui` | sonnet | ui | `ROUND/review-ui.md` |
| code | `factory-review-code` | sonnet | code | `ROUND/review-code.md` |
| approver | `factory-approver` | opus | | `JOB/decision.md` |

`MAX_ROUNDS = 2`. This is the number of review rounds per pass. A pass starts when a job is created, and again at each rework.

The diagram and this table are authoritative:
- Spawn each agent with its `subagent_type`, and pass the table's `model` explicitly.
- To add a reviewer, add a box, a table row, and an agent file in `~/.claude/agents/factory/`. The reviewer set is the rows that have a Key.
- "main" in the diagram means BASE.

For `/factory` runs, these rules override any global CLAUDE.md delegation policy:
- Use the models in the table, including Opus agents.
- Reviewers share the job's worktree read-only.
- Merge locally, with no ticket or PR.
- **Never push. Never force-push. Never `git branch -D`.**

## Names

| Name | Meaning |
|---|---|
| `ROOT` | The main checkout. Run every command from here. |
| `BOARD` | `python "${CLAUDE_SKILL_DIR}/board.py"`. Keep the quotes. If `python` is not a real Python 3 (the Windows Store stub), use `py -3` or `python3`. Subcommands: `init` · `new "<title>" [--max-round N]` · `next [--max-round N]` · `set <id> k=v …` · `round <id> <keys…>` · `get <id>` (prints the job as JSON) |
| `JOB` | `factory/jobs/<id>/` |
| `WT` | `.worktrees/<id>/`: the git worktree, on branch `factory/<id>` |
| `ROUND` | `factory/jobs/<id>/round-<N>/` |
| `BASE` | The base branch recorded in `factory/profile.md` |

**Free text on the command line.** Feature titles and notes go to BOARD as one double-quoted line:
- Replace each `` ` ``, `$`, `"`, and `\` with `'`.
- Join lines with spaces.
- Drop any leading `-`.
- Keep notes under about 120 characters.

**Needs-human with a note** means `BOARD set <id> stage=needs-human note="<text>"`. Then tell the user, and stop driving that job.

**Reading a verdict line.** Read only line 1. Strip a BOM, any `\r`, and surrounding whitespace, then compare it exactly.

**Agent prompts.** Give agents **absolute** paths. A subagent's shell starts in ROOT, and `cd` does not persist between commands. Use this template:
```
Job: <id> - <title>
Feature: <the full feature request>              (spec-writer only)
Repo root: <ROOT>
Job dir: <ROOT>/factory/jobs/<id>
Worktree: <ROOT>/.worktrees/<id>  (branch factory/<id>, base <BASE>)   (builder, reviewers, approver)
Round: <N>  Round dir: <ROOT>/factory/jobs/<id>/round-<N>               (reviewers, builder on resume)
```

## 0. Bootstrap (every run)

1. Find ROOT with `git rev-parse --show-toplevel`. If this is a linked worktree, use the parent of `git rev-parse --path-format=absolute --git-common-dir` instead.
2. If this isn't a git repo, or it has no commits, ask with AskUserQuestion: initialize it (`git init -b main` plus an initial commit), or stop.
3. Run `BOARD init`. It creates `factory/`, refreshes `dashboard.html`, and adds `/factory/` and `/.worktrees/` to `.git/info/exclude`, so factory state never lands in the project's history.
4. If `factory/profile.md` is missing, inspect the repo (manifests, CI config, CLAUDE.md, README, existing tests) and write it with these sections:
   - Language & framework
   - **Base branch**: the branch ROOT is on, normally `main`
   - Install
   - **Test command**: must be runnable from a worktree root. If there are no tests yet, write "none yet: the builder sets up the language's standard runner".
   - Lint/build
   - Conventions: layout, naming, test style
   - UI surface: none, or where it lives
5. Dashboard:
   - If `factory/.dashboard-port` names a port where `curl -sf http://127.0.0.1:<port>/board.json` returns this repo's `project`, reuse that port.
   - Otherwise, take the first port from 8700 upward that nothing answers on. Start `python -m http.server <port> --bind 127.0.0.1 -d factory` in the background from ROOT, and write the port to `factory/.dashboard-port`.
   - Give the user `http://127.0.0.1:<port>/dashboard.html`.

## Commands

- **`/factory <feature>`**: run `BOARD new "<feature>" --max-round 2` (use MAX_ROUNDS). It prints the job id. Run the loop.
- **`/factory next`**: run `BOARD next --max-round 2` (use MAX_ROUNDS). It prints `<id><TAB><title>` and ticks the item in `factory/backlog.md`. Then **run the loop for that id**, using the title as the feature. If it prints `empty`, tell the user the backlog is empty and stop.
- **`/factory approve <id>`**: the job must be `needs-human` (check with `BOARD get <id>`). Run **Merge**. A human approval overrides an ESCALATE or leftover CHANGES. It does not override merge conflicts or failing tests, because Merge re-checks both. For those, tell the user to use `rework`.
- **`/factory rework <id> <note>`**: refuse if the job is merged. This is also how to restart a job orphaned by a closed session.
  1. Append `## Rework <date>` and the note to `JOB/rework.md`. That file belongs to you, the orchestrator. Delete `JOB/decision.md` if it exists.
  2. Read `round` from `BOARD get <id>`. Run `BOARD set <id> stage=build decision=null note= max_round=<round + MAX_ROUNDS>`.
  3. Then:
     - If `JOB/spec.md` is missing, run `BOARD set <id> stage=spec` and go to step 1.
     - If branch `factory/<id>` doesn't exist, go to step 2.
     - Otherwise, recreate WT if it's gone (`git worktree add .worktrees/<id> factory/<id>`). **Resume the builder** with: "Read `JOB/rework.md` and address the newest note. Re-run the tests, commit, and append `## Rework response` to build.md." Run the step 2 checks, then go to step 3.

Many jobs can be in flight at once. The user may start another `/factory` while agents run, and other sessions may run jobs in this repo. Each job advances on its own agents' completion notifications, so don't poll. Act only on jobs this session started or the user named, and re-check `BOARD get <id>` before acting on one.

## The loop for job `<id>`

**1. Spec.**
- Spawn `factory-spec-writer`.
- When it finishes, check that `JOB/spec.md` exists. If it doesn't, set needs-human with the note "no spec written".

**2. Build.**
1. Run `git worktree add .worktrees/<id> -b factory/<id> <BASE>`.
2. Run `BOARD set <id> stage=build`.
3. Note which paths `git status --porcelain` shows dirty in ROOT.
4. Spawn `factory-builder` with **`name: builder-<id>`**.
5. Run `BOARD set <id> builder=<agent id>`.

When the builder finishes, check all of the following:
- `JOB/build.md` exists.
- `git -C .worktrees/<id> status --porcelain` is empty.
- `git rev-list --count <BASE>..factory/<id>` is above 0.

If any check fails, resume the builder once and name the gap. If a check still fails, set needs-human with a note.

If ROOT has newly dirty paths that look like the job's files, tell the user the builder may have written outside its worktree. Other sessions and the user also work in ROOT, so this is a warning, not a failure.

**3. Review round.**
1. Run `BOARD round <id> security ux ui code` with the table's keys. It prints N.
2. Create `ROUND/`.
3. Spawn every reviewer **in one message**.

**4. WAIT FOR ALL.**
- Each time a reviewer finishes, read the verdict line of its file and run `BOARD set <id> reviews.<key>=PASS` (or `=CHANGES`), so the dashboard chips fill in live.
- **Fail closed:** anything other than `VERDICT: PASS` counts as CHANGES.
- If a reviewer finished without writing its file, re-spawn it once. If the file is still missing, set needs-human.
- The round is done **only when listing `ROUND/` shows a review file for every key**. A count of notifications doesn't qualify. Never resume the builder while the round is incomplete.

**5. Route.** Read `round` and `max_round` from `BOARD get <id>`.
- **All PASS:** go to step 6.
- **Any CHANGES, and `round < max_round`:**
  1. Run `BOARD set <id> stage=build`.
  2. **Resume the builder** with: "Round N reviews are in `<ROUND abs>`. Address every required change, re-run the tests, commit, and append `## Round N response` to build.md."
  3. Run the step 2 checks, then go to step 3.
- **Any CHANGES, and `round >= max_round`:** run `BOARD set <id> stage=needs-human note="still CHANGES after round N: <keys>"`. Tell the user and stop.

**6. Approve.**
1. Delete any old `JOB/decision.md`, which is left over from an earlier pass.
2. Run `BOARD set <id> stage=approve`.
3. Spawn `factory-approver`.
4. Read the verdict line of `JOB/decision.md`:
   - If it is `APPROVE`, run `BOARD set <id> decision=APPROVE`, then **Merge**.
   - If it is anything else, or the file is missing, fail closed. Run `BOARD set <id> decision=ESCALATE stage=needs-human note="<one-line reason from decision.md>"`. Tell the user they can run `/factory approve <id>` or `/factory rework <id> <note>`.

## Merge

1. **Preconditions.** `git branch --show-current` in ROOT must print BASE, and `git -C .worktrees/<id> status --porcelain --untracked-files=no` must be empty. If either fails, set needs-human with the note "root not on <BASE>" or "worktree has uncommitted changes".
2. **Bring the branch up to date.** Run `git -C .worktrees/<id> merge --no-edit <BASE>`. On conflict, run `merge --abort` and set needs-human with the note "conflicts with <BASE>".
3. **Test.** Run the profile's test command inside the worktree. If it fails, set needs-human with the note "tests fail after merging <BASE>".
4. **Fast-forward.** In ROOT, run `git merge --ff-only factory/<id>`.
   - If BASE moved in the meantime, repeat from step 2, up to 3 tries. After that, set needs-human with the note "<BASE> kept moving".
   - If git reports `index.lock`, wait a few seconds and retry.
   - On any other failure, set needs-human with git's one-line message.
5. As soon as the fast-forward succeeds, run `BOARD set <id> stage=merged note=`. If any step before this fails in a way not covered above (for example, a missing branch or worktree), set needs-human with git's one-line message.
6. Clean up, best effort: `git worktree remove --force .worktrees/<id>`, then `git branch -d factory/<id>`.
7. Report `git log -1 --oneline`.

## Resume the builder

1. Send to `builder-<id>` with `SendMessage`. Load SendMessage via ToolSearch `select:SendMessage` if it isn't loaded. If the name isn't found, use the agent id from `BOARD get <id>`.
2. If neither works because the job came from another session, spawn a fresh `factory-builder` named `builder-<id>`. Give it the builder prompt plus "This is a resume: read build.md, rework.md and the latest round folder first". Record its new agent id.

## Talking to the user

- After each stage change, write one short line, for example `003-rate-limiting: round 1 → security CHANGES, ux PASS, ui PASS, code PASS`.
- At the end, report the outcome, the branch or merge commit, and the dashboard URL.
- Don't paste agents' file contents into chat. They live in `JOB/`.
