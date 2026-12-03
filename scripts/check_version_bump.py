"""Validate the VERSION change of the current branch against main.

A branch either leaves the series of main unchanged (patch), moves to the next minor, or moves to
the next major with the minor reset. A branch that kept VERSION while main moved on inherits the
series of main at merge time, so it is a patch as well.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from scripts.resolve_version import MAIN_REF, ROOT_FOLDER, VersionError, read_series


_CHECKED = re.compile(r"^\s*[-*]\s*\[[xX]\]\s*(patch|minor|major)\b", re.IGNORECASE | re.MULTILINE)
_BREAKING = re.compile(r"^(?:\w+(?:\([^)]*\))?!:|BREAKING[ -]CHANGE:)", re.MULTILINE)
_FEATURE = re.compile(r"^feat(?:\([^)]*\))?:", re.MULTILINE)


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True)
    return result.stdout.strip()


def _format(series: tuple[int, int]) -> str:
    return f"{series[0]}.{series[1]}"


def classify_bump(root: Path, main: str = MAIN_REF) -> str:
    series = read_series(root)
    main_series = read_series(root, main)
    fork_series = read_series(root, _git(root, "merge-base", "HEAD", main))
    if series in (fork_series, main_series):
        return "patch"
    major, minor = main_series
    if series == (major, minor + 1):
        return "minor"
    if series == (major + 1, 0):
        return "major"
    raise VersionError(
        f"VERSION {_format(series)} is not a valid next step from {_format(main_series)} on main; "
        f"use {major}.{minor + 1} for a minor change or {major + 1}.0 for a major change"
    )


def branch_messages(root: Path, main: str = MAIN_REF) -> str:
    fork = _git(root, "merge-base", "HEAD", main)
    return _git(root, "log", "--format=%B", f"{fork}..HEAD")


def declared_impact(description: str) -> str:
    found = {impact.lower() for impact in _CHECKED.findall(description)}
    if len(found) != 1:
        raise VersionError(
            "select exactly one version impact in the pull request description: "
            "Patch, Minor or Major"
        )
    return found.pop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the VERSION change of the branch.")
    parser.add_argument("--main", default=MAIN_REF, help="Reference of the target branch.")
    parser.add_argument(
        "--impact-from-env",
        metavar="VARIABLE",
        help="Environment variable holding the pull request description to check against.",
    )
    args = parser.parse_args(argv)
    try:
        bump = classify_bump(ROOT_FOLDER, args.main)
        messages = branch_messages(ROOT_FOLDER, args.main)
        if _BREAKING.search(messages) and bump != "major":
            raise VersionError(
                "a commit on this branch declares a breaking change; bump VERSION to the next major"
            )
        if args.impact_from_env:
            declared = declared_impact(os.environ.get(args.impact_from_env, ""))
            if declared != bump:
                raise VersionError(
                    f"the description indicates a {declared.upper()} change, "
                    f"but the VERSION file is set to {bump.upper()}"
                )
        elif bump == "patch" and _FEATURE.search(messages):
            print(
                "[WARNING] A commit on this branch adds a feature; consider a minor VERSION bump.",
                file=sys.stderr,
            )
    except (OSError, VersionError, subprocess.CalledProcessError) as error:
        detail = getattr(error, "stderr", "") or error
        print(f"[ERROR] Version check failed: {detail}", file=sys.stderr)
        return 1
    print(f"Version impact: {bump}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
