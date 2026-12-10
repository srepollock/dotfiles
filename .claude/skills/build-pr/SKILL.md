---
name: build-pr
description: Implement a roadmap item with a subagent, review it against the CLAUDE.md Security Review Checklist, run CI stages sequentially, then hand off to /ship-changes for the issue, branch and PR. Use only when the user types /build-pr.
argument-hint: "<roadmap item, issue number, or task description>"
disable-model-invocation: true
---

# /build-pr

Task: `$ARGUMENTS`

This session is the orchestrator. It writes the briefs, reads every agent report, and makes the final call. It never delegates the GitHub writes.

## 0. Preflight

- Run `git fetch && git status` and check `origin/trunk` for existing work on this item. If trunk has moved, or the item is already in flight, stop and tell the user.
- Resolve `$ARGUMENTS` into a concrete spec. If it names a ROADMAP.md entry or an issue number, read it. If the scope is ambiguous, ask the user now. Subagents can't ask questions.
- Detect the package manager from the committed lockfile, and the project's test, lint and build commands.

## 1. Implement

Spawn one implementer:
- `Implementer` if there is a written plan or TODO list.
- `Feature-Builder` if the item only has requirements.

The brief must contain the spec, the exact paths in scope, the test/lint/build commands, and the **Security Review Checklist copied verbatim from CLAUDE.md**. The implementer must self-check its changes against every checklist item and report the result per item before saying it is done. Tell it not to run the full CI suite, only the tests for the code it touched.

## 2. Review

Spawn a **separate** `pr-review-toolkit:code-reviewer`, which has not seen the implementer's reasoning. Brief it with:
- the diff scope: `git diff <base>...HEAD` plus uncommitted changes
- the spec
- the Security Review Checklist, copied verbatim

Have it return findings as `file:line → issue → checklist item or category → severity`, or `NO ISSUES`.

## 3. Fix rounds (max 3)

Send the findings back to the implementer via SendMessage, so it keeps its context. Then re-review with a fresh reviewer. Re-check any finding yourself before you accept a claim that it's fixed. Stop after the reviewer reports `NO ISSUES`, or after **3 rounds**. If findings are still open after round 3, stop and show them to the user. Do not keep looping.

## 4. CI, sequentially

Memory is limited. Run the stages one at a time, scoped to the changed packages where the tooling allows it: tests, then lint, then build. Never run them in parallel, and never while a subagent build is running.

Classify every failure:
- **Code**: a test, type, lint or build error caused by the change. Go back to step 3. This counts toward the round cap.
- **Infra**: no runner assigned, a billing block, an OOM kill, or a network or registry outage. Report it as infrastructure and don't retry endlessly. One retry at most, for a transient error.

## 5. Ship

Invoke `/ship-changes`. It commits, proposes the issue, labels, milestone and branch name, **waits for the user's single confirmation**, then creates the issue, the `feat/<n>` or `fix/<n>` branch and the PR, and adds them to the project board. Do not call `gh pr create` directly.

## 6. Report

- the PR URL
- the CI status for each stage, with failures marked as code or infra
- checklist results: each item pass or fail, with evidence
- the number of review rounds used, and any findings left open
- blockers
