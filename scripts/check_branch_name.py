"""Validate that a branch is named '<type>/<description>' with a Conventional Commits type.

The branch checked is, in order: the --branch argument, the remote branch of the push being made
(set by pre-commit in a pre-push hook), and the branch checked out. Pushes of anything other than
a branch, such as a tag, are not checked.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

from scripts.check_commit_message import TYPES
from scripts.resolve_version import ROOT_FOLDER


EXEMPT = ("main",)
_HEADS = "refs/heads/"
_NAME = re.compile(rf"(?:{'|'.join(TYPES)})/[a-z0-9]+(?:-[a-z0-9]+)*")


def _current_branch() -> str:
    result = subprocess.run(
        ["git", "symbolic-ref", "--quiet", "HEAD"], cwd=ROOT_FOLDER, capture_output=True, text=True
    )
    return result.stdout.strip()


def target_branch(argument: str | None) -> str | None:
    ref = argument or os.environ.get("PRE_COMMIT_REMOTE_BRANCH") or _current_branch()
    if not ref:
        return None
    if ref.startswith(_HEADS):
        return ref.removeprefix(_HEADS)
    return None if ref.startswith("refs/") else ref


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the name of a branch.")
    parser.add_argument("--branch", help="Branch to check instead of the one being pushed.")
    args = parser.parse_args(argv)
    branch = target_branch(args.branch)
    if branch is None or branch in EXEMPT or _NAME.fullmatch(branch):
        return 0
    print(
        f"[ERROR] Branch name {branch!r} does not follow '<type>/<description>'.\n"
        f"        Types: {', '.join(TYPES)}.\n"
        "        The description is lowercase kebab-case: letters, digits and single hyphens,\n"
        "        for example 'feat/add-modulo' or 'fix/123-division-by-zero'.\n"
        "        Rename it with: git branch -m <new-name>",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
