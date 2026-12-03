import re
import sys
from pathlib import Path


TYPES = (
    "build",
    "chore",
    "ci",
    "docs",
    "feat",
    "fix",
    "perf",
    "refactor",
    "revert",
    "style",
    "test",
)
_HEADER = re.compile(rf"(?:{'|'.join(TYPES)})(?:\([\w./-]+\))?!?: \S.*")
_GENERATED = re.compile(r'(?:Merge |Revert "|fixup! |squash! |amend! )')


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: check_commit_message.py <message file>", file=sys.stderr)
        return 2
    lines = Path(args[0]).read_text(encoding="utf-8").splitlines()
    header = next((line for line in lines if line.strip() and not line.startswith("#")), "")
    if _GENERATED.match(header) or _HEADER.fullmatch(header):
        return 0
    print(
        f"[ERROR] Commit message header {header!r} does not follow Conventional Commits.\n"
        "        Expected '<type>(<scope>)!: <description>'; the scope and '!' are optional.\n"
        f"        Types: {', '.join(TYPES)}.\n"
        "        Mark a breaking change with '!' or a 'BREAKING CHANGE:' footer; it requires a\n"
        "        major VERSION bump.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
