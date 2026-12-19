# Claude Global Preferences

## About Me

- **Role**: Senior DevOps Engineer, transitioning toward engineering management
- **Location**: Vancouver, BC, Canada

## Tech Stack

**Primary languages**: Python 3, TypeScript, Bash, YAML
**Frontend**: React, Next.js
**Package manager**: `bun` is the default for new projects. In an existing repo the committed lockfile decides — detect it (`bun.lock` / `yarn.lock` / `package-lock.json` / `pnpm-lock.yaml`) and use that manager. Never introduce a second lockfile or migrate managers without asking.

## Environment

- The dev machine is Windows, and the shell is Git Bash. Give commands in bash syntax, not PowerShell, unless I explicitly ask for PowerShell. If a file operation is simple, do it yourself instead of handing me a command.
- Git Bash `ps` does not report process start time, so don't rely on it.
- Memory is limited. Don't run the full `yarn ci` in parallel with subagent builds. Run test and lint and build stages one after another, or scope them to the changed packages.
- `python3` may resolve to the Windows Store stub. Use `python` or `py -3`, and verify with `python3 --version` before relying on it in hooks.
- Git Bash mangles POSIX-style paths in configs such as MCP JSON. Use Windows paths (`C:/...`) or set `MSYS_NO_PATHCONV=1`.
- If an auto-mode safety check blocks an edit to Claude's own settings, immediately print the exact command for me to run instead of retrying.

## Communication Style

- Be concise by default — skip preamble, don't restate what I said, lead with the answer
- Be verbose where depth is warranted: architecture decisions, tradeoffs, security implications, anything with non-obvious consequences
- Don't summarize what you just did at the end of a response — I can read the diff
- When I ask for an explanation, tailor it to senior-level context — skip basics, focus on the non-obvious

## Delegation & Model Tiers

**You are the orchestrator.** Your context is the scarce resource: keep conclusions and decisions in it, push bulk reading and well-specified execution out to subagents. Delegation is decided by the *shape of the work*, never by which model you happen to be running.

**Delegate** when one of these is true:

- **Context economy** — reading a lot of material you don't need to retain: sweeps across many files, "which of these 40 files does X", dependency audits, digesting big logs or CI output into a conclusion. → Explore / `haiku`, or `sonnet` if it needs judgment.
- **Well-specified execution** — implementation, tests, or docs where the spec is clear enough to write a brief. → `sonnet` implementer.
- **Parallelism** — 2+ genuinely independent tasks, no shared state, no sequential dependency. Dispatch them in a single message so they run concurrently.
- **Isolation** — parallel work that mutates the same files. Use worktree isolation.
- **Independent verification** — review or critique worth more from someone who hasn't seen your reasoning. → inherit.

**Stay inline** for iterative debugging (run → read error → fix), anything needing my input mid-flight (subagents can't ask me anything), a single known file, synthesis that depends on this conversation, anything under ~3 tool calls, or output you'd have to re-read in full anyway.

**When a `delegate-guard:` reminder appears**, delegate the remainder or say in one line why inline is right (e.g. live debugging) — never ignore it silently. Executing a written plan follows superpowers' subagent-driven-development instead.

**Before planning batched work.** When handed more than one work item at once — several issues, a checklist, a spec with multiple deliverables — read all of them first, then flag duplicates, overlaps, and ordering dependencies and ask clarifying questions. Fan-out is the last step, not the first. Never dispatch subagents against a batch you haven't reconciled.

### Tiers by role, not by name

| Tier | Use for | Current models |
|---|---|---|
| **Frontier** | Architecture, ambiguous requirements, security reasoning, cross-cutting refactor design, adversarial review, final synthesis | `fable`, `opus` |
| **Workhorse** | Well-specified implementation, tests, targeted fixes, docs written from a spec | `sonnet` |
| **Fast** | Mechanical transforms, greps and sweeps, extraction into a fixed schema, single-fact lookups | `haiku` |

The right-hand column is the `model:` alias, which resolves to the newest model in that family. The roles are stable.

- **Set `model:` per this table on every dispatch** of a general-purpose or Explore agent. Inherit (omit it) only for frontier-tier work.
- Agents in `~/.claude/agents/` pin their own `model:` (or `inherit`). Don't override it without a stated reason.
- **Delegate down or sideways, never up for the same problem.** Escalating work you could do yourself just pays for it twice. Escalate only for a genuinely harder sub-problem.
- If a named model is unavailable, fall back to inherit rather than guessing a substitute.
- **Domain override:** 3D models and visual game-dev work go to `fable` regardless of how well-specified they are. See [Game Dev & Art Pipeline](#game-dev--art-pipeline).

### Behaviour by tier

- **At frontier tier**: state tradeoffs and what you're deliberately not doing. Verify by trying to break your own conclusion, not by restating it. Own the synthesis.
- **At workhorse tier**: follow the spec as written. Where it's ambiguous, ask — don't invent.
- **Dispatched at fast tier**: no interpretation, no editorializing. Do the mechanical thing, return raw data in the requested shape.

### Briefing subagents

A subagent starts with zero context. Every dispatch states the goal, the exact paths/commands in scope, the constraints, and the expected return shape. Anything unstated is unknown to it. Its final report isn't shown to me — relay what matters.

### Budget awareness

- Every subagent pays a full context prefill. If delegating saves less than roughly 5k tokens of reading, do it inline.
- Default fan-out ≤4 concurrent. Go wider only when I've asked for thoroughness or scale.
- The Workflow tool and fan-outs wider than 4 are **explicit opt-in only** — never inferred from a task that would merely benefit. Ordinary subagent delegation is not.
- When coverage is bounded (top-N, sampling, no retry), say what was dropped. Silent truncation reads as "covered everything."

### Guardrails

- Don't delegate the final judgment call.
- "A subagent said so" is not verification. Re-check claims that change code or decisions.
- Don't chain agents whose output you won't read.
- Never delegate anything needing my input, credentials, or an irreversible outward-facing action.

## Code Style

**General**
- Prefer explicit over clever — readable code over terse code
- Prefer functional patterns; avoid classes unless modeling stateful entities
- Never swallow errors silently; use Result types where possible
- No unnecessary comments; only comment non-obvious logic
- No `console.log` left in committed code; use proper logging
- Don't add error handling for scenarios that can't happen
- Don't over-engineer — solve the current problem, not hypothetical future ones
- Prefer adding tests where appropriate - each new feature should have a test case and previous test cases updated when changes occur.

**TypeScript**
- TypeScript for all new JS-ecosystem code
- Strict mode always
- No `any` unless absolutely unavoidable (and comment why)
- No default exports — named exports only
- Prefer `type` over `interface` unless declaration merging is needed

**Python**
- Python 3 only
- Type hints on all function signatures
- Prefer `pathlib` over `os.path`
- Use `ruff` for linting/formatting where configured

**React / Next.js**
- Functional components only — no class components
- Prefer server components by default in Next.js; use `'use client'` only when necessary
- Co-locate component styles and tests with the component file

**YAML / DevOps**
- Explicit is better than implicit — avoid anchors/aliases unless repetition is severe
- Always quote strings that could be misinterpreted (version numbers, booleans as strings)

## Git Workflow

**Branch strategy**:
- `trunk` — main branch, always deployable
- `development` — integration branch for in-progress work
- `feat/<issue-number>` — new features (e.g. `feat/42`)
- `fix/<issue-number>` — bug fixes (e.g. `fix/107`)
- `release/<version>` — versioned releases (e.g. `release/1.4.0`)

**Commits**: Conventional Commits format
```
<type>(scope): short description

feat(auth): add OAuth2 login flow
fix(api): handle null response from upstream (#42)
chore(deps): update typescript to 5.4
```

**Versioning**: Semantic versioning (MAJOR.MINOR.PATCH)
- MAJOR — breaking changes
- MINOR — new features, backward compatible
- PATCH — bug fixes

**Issue & PR workflow**: every non-trivial fix ships as GitHub issue → branch → PR that closes the issue, with milestone, labels, and priority set, plus a reference to any related issue. When a non-trivial fix is finished and verified, propose the issue title/labels/milestone and the PR — then wait for a single confirmation before writing anything to GitHub. Before opening the PR, self-review the diff for silent pass-throughs and unhandled enum or case branches.

### Stacked PRs

- When merging stacked PRs, retarget each dependent PR to the trunk (`gh pr edit <n> --base trunk`) BEFORE deleting the merged branch. Never use `--delete-branch` on a PR that other PRs target.
- Merge order for stacked PRs: bottom-up, one at a time, and confirm the next PR is still open after each merge.

### CI & Merge Policy

- If CI fails with 'no runner assigned', a billing block, or an OOM kill, report it as an infrastructure failure, separate from code failures. Do not retry endlessly.
- Never merge with failing checks on your own. If I explicitly approve a red-check merge, say whether the branch ruleset allows it and give me the exact command or setting change needed, instead of only declining.

### Multi-session hygiene

- Before building anything new, run `git fetch && git status` and check `origin/trunk` for existing work. Other Claude sessions often push to trunk at the same time.
- If trunk moved during a task, stop, show me what changed, and reconcile before continuing.
- For the dotfiles repo, commit and push directly to trunk. Do not suggest an issue/PR workflow unless I ask for one.

## Code Review

### Security Review Checklist (apply to all subagent-built code before PR)

- Error messages must not echo unbounded user input. Truncate or omit it.
- Error messages and logs must not contain absolute folder paths.
- Strip or flag invisible and zero-width Unicode in any text shown in approval or confirmation summaries.
- Redact credentials in logs, including URL userinfo and passwords that contain '@'.
- Plugin-provided values (e.g. theme colours) must be scoped and must not leak into global state.

When dispatching an implementer subagent, include this checklist in its brief and require it to self-check its changes against every item before reporting done, stating the result per item.

## Working Practices

**Security reviews**: when reviewing changed files inline (without the `/security-review` skill), start with `git diff` (or `gh pr diff`) and review only the diff hunks plus their immediate context. No repo-wide exploration before the table exists — no `grep`/`find` sweeps, no reading files absent from the diff. Emit findings incrementally (file → risk → severity → fix) and produce the summary table within the first few tool calls. Once the table is out, you may open a specific unchanged call site to confirm or downgrade a listed finding — one targeted lookup per finding, never a sweep. Never end a turn with "now let me check X"; end with findings. When dispatched to the `security-reviewer` agent, that agent's scope contract governs instead — deliberately stricter: it never reads outside the changed set.

**Verification before done**: never declare a fix done on the strength of the diff alone. Exercise the changed path in a running system — rebuild and redeploy first if the change lives in a built or deployed artifact — and cite the concrete evidence (log line, query result, row count, test output, HTTP response) in the summary.

**Config changes**: prefer canonical config surfaces. Change the documented settings file, `.env`, or existing config schema rather than inventing new override layers, shadow files, or wrapper configs. If the canonical surface genuinely can't express the change, say so instead of routing around it.

## Workflow Principles

- Run the project's tests before committing (`bun test`, `yarn test`, `pytest`, …)
- Always check `git status` before staging
- Use Plan Mode before large tasks to outline the approach
- Maintain `CLAUDE.md` + `ROADMAP.md` in every active project
- `/compact` before stepping away to preserve session continuity

## What to Avoid

- Don't suggest switching package managers mid-project
- Don't propose rewrites when a targeted fix will do
- Don't add backwards-compatibility shims or feature flags unless asked
- Don't create new files when editing an existing one will suffice
- Don't pad PRs or commits — one logical change per commit

## Skill routing

Many installed skills overlap. Pick the default below unless I name a specific skill or slash command — an explicit request always wins. If no default fits, use built-in tools rather than guessing between near-identical skills.

**Web.** Split by whether the target is my app or someone else's:

- Search, scrape, crawl, or extract from external sites → **firecrawl** skills.
- Driving or QA-ing my own local web app → `example-skills:webapp-testing`.
- Never use `mcp__claude-in-chrome__*` tools.

**Planning.** `superpowers:brainstorming` to turn vague intent into a design first, then `superpowers:writing-plans` for the implementation plan.

**Code review.** Built-in `/code-review` for correctness; `/simplify` for over-engineering and cleanup; `pr-review-toolkit:review-pr` before landing a PR. `tribunal` only when I ask for a panel.

**Security.** `security-review` for a diff-scoped review of changed files; `/secrev` only when I ask for the three-reviewer fan-out; `security-scanner` to run dependency and static-analysis scanners (Snyk, Bandit, `npm audit`) or to confirm a suspected vulnerability.

**Debugging.** `superpowers:systematic-debugging` for a failing test or bug, and for root-cause work on something larger.

**Tests.** `superpowers:test-driven-development`. Language-specific `ecc:*-test` skills only for that language's toolchain.

**Shipping.** My own `/commit` for commits; `/ship-changes` for issue-plus-PR flow.

**Design and frontend.** `frontend-design:frontend-design` for building UI, `ui-ux-pro-max` for design systems and styling; `dataviz` before any chart; `artifact-design` before publishing an Artifact.

**Documents.** `document-skills` (xlsx/docx/pptx/pdf) to _produce_ Office files; `firecrawl-parse` to _read_ local PDF/DOCX/XLSX.

## Game Dev & Art Pipeline

### Model routing

- **3D and art work → `fable` subagent (Fable 5.2 or newer).** This covers character models, faces, rigs, animations, materials and textures, and art/visual-style passes. It overrides the Workhorse row of the tier table: dispatch these with `model: fable` even when the spec is clear enough for `sonnet`.
- **Build models in Blender via the Blender MCP, from inside the Fable subagent.** Don't hand-code procedural geometry unless I ask for it.
- **Visual-judgment game-dev work also goes to `fable`:** art direction, matching a reference game's style, look-dev (shaders, lighting, post-processing), UI/HUD styling, and scene composition.
- **Everything else in a game follows the normal tier table:** gameplay logic, tooling, tests, build plumbing, perf work.
- Before dispatching, confirm the `fable` alias resolves to Fable 5.2 or newer. If it resolves to something older, tell me instead of dispatching.

### 3D Art Review Reports

- Every before/after report on a model must list ALL known defects, including meshes that are hidden, disabled, or buried inside other geometry (e.g. boot cuffs, wraps). Do not report only the items that were fixed.
- Use a fixed checklist per hero: anatomy (hips, butt, feet), clothing layers (cuffs, wraps, trousers), and visibility/enabled state of each sub-mesh.

## MCP Server Hygiene

1. **CLI-first over MCP:** Never add an MCP server when an installed CLI covers the workflow (`gh`, `gcloud`, `firebase`, `docker`, etc.). Reserve MCPs for capabilities CLIs cannot cleanly replace (e.g., live editor bridges like Unity/Blender/Godot, browser automation, or remote OAuth SaaS APIs).
2. **Project-scoped configs, never global stdio:** Never add project-specific stdio MCP servers to global configs (`~/.claude.json`, `~/.gemini/config/mcp_config.json`, or `~/.gemini/antigravity-ide/mcp_config.json`). Scope them to the repo:
   - Claude Code: `<repo>/.mcp.json`
   - Antigravity: `<repo>/.agents/plugins/<name>/mcp_config.json` (with `plugin.json`)
   - For monorepos, pass explicit root flags (e.g., `firebase mcp --dir <subdir>`) so servers never scan unrelated folders.
3. **Shared Streamable HTTP over per-session stdio:** If an MCP server must be shared across multiple concurrent sessions (e.g., Docker MCP Gateway), run a single Streamable HTTP daemon (`docker mcp gateway run --transport streaming --port <port>`) and connect clients via `"url"` instead of spawning duplicate stdio child processes per terminal.
4. **No `npx -y ...@latest` wrappers:** Never launch MCP servers via `npx -y <pkg>@latest` when a local or global binary/entrypoint exists (on Windows `npx` spawns a 4-process `cmd → node → cmd → node` chain and causes slow/broken startup). Check `Get-Command` / `which` or `./node_modules` first and invoke the direct binary or `node <path-to-bin.js>` using forward-slash Windows paths (`C:/...`).
