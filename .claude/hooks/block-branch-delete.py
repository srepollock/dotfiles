"""PreToolUse(Bash) hook: block remote branch deletion so dependent stacked PRs get retargeted first."""

import json
import re
import sys

PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"--delete-branch\b"),
    re.compile(r"\bgh\s+pr\s+merge\b.*\s-d(\s|$)"),
    re.compile(r"\bgit\s+push\b.*\s(--delete|-d)(\s|$)"),
    re.compile(r"\bgit\s+push\s+\S+\s+:\S"),
]


def main() -> int:
    payload = json.load(sys.stdin)
    command: str = payload.get("tool_input", {}).get("command", "")
    if any(p.search(command) for p in PATTERNS):
        print(
            "Blocked: retarget dependent PRs (gh pr edit <n> --base trunk) before deleting branches. "
            "If no PR targets this branch, ask the user to delete it manually.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
