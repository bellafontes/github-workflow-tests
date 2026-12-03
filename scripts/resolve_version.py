"""Single source of the package version for releases, release candidates and local builds.

`VERSION` holds the MAJOR.MINOR series. On `main`, the patch is the number of commits on the
first-parent chain since the commit that last changed `VERSION`; every first-parent commit is a
pull request merge, so the patch counts the merges of the series and the merge that bumps
`VERSION` resolves to patch 0.

A commit outside `main` has no final version. It resolves to the next release candidate of the
version its merge would produce: patch 0 of the new series when the branch changes `VERSION`,
otherwise the patch after the current tip of `main`.

Kept stdlib-only: the CI resolves the version on a bare runner interpreter before any project
dependency is installed, and `build.py` imports it for local builds.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path


ROOT_FOLDER = Path(__file__).resolve().parent.parent
SERIES_FILE = "VERSION"
MAIN_REF = "origin/main"
DEV_FALLBACK = "0.0.0.dev0"

_SERIES = re.compile(r"(\d+)\.(\d+)")
_CANDIDATE_TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)-rc\.(\d+)")


class VersionError(RuntimeError):
    pass


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True)
    return result.stdout.strip()


def _is_ancestor(root: Path, rev: str, of: str) -> bool:
    result = subprocess.run(
        ["git", "merge-base", "--is-ancestor", rev, of], cwd=root, capture_output=True
    )
    return result.returncode == 0


def read_series(root: Path, rev: str = "HEAD") -> tuple[int, int]:
    text = _git(root, "show", f"{rev}:{SERIES_FILE}")
    match = _SERIES.fullmatch(text)
    if match is None:
        raise VersionError(f"{SERIES_FILE} must hold MAJOR.MINOR, found {text!r}")
    return int(match[1]), int(match[2])


def count_patch(root: Path, rev: str = "HEAD") -> int:
    # --first-parent makes a merge commit count as the change to VERSION, so the anchor is the
    # merge on main rather than the feature-branch commit it brought in.
    anchor = _git(root, "log", "-1", "--first-parent", "--format=%H", rev, "--", SERIES_FILE)
    if not anchor:
        raise VersionError(f"{SERIES_FILE} is not committed")
    return int(_git(root, "rev-list", "--count", "--first-parent", f"{anchor}..{rev}"))


def resolve_base(root: Path, rev: str = "HEAD") -> str:
    major, minor = read_series(root, rev)
    return f"{major}.{minor}.{count_patch(root, rev)}"


def _require_full_history(root: Path) -> None:
    if _git(root, "rev-parse", "--is-shallow-repository") == "true":
        raise VersionError("a shallow clone cannot count the patch; fetch the full history")


def _tag_exists(root: Path, tag: str) -> bool:
    return bool(_git(root, "tag", "--list", tag))


def _on_main(root: Path, main: str) -> bool:
    head = _git(root, "rev-parse", "HEAD")
    return head in _git(root, "rev-list", "--first-parent", main).split()


def predict_merged_base(root: Path, main: str = MAIN_REF) -> str:
    series = read_series(root)
    main_series = read_series(root, main)
    fork = _git(root, "merge-base", "HEAD", main)
    # The merge keeps the branch's VERSION only when the branch changed it and main has not
    # already moved to the same series.
    if series != read_series(root, fork) and series != main_series:
        return f"{series[0]}.{series[1]}.0"
    return f"{main_series[0]}.{main_series[1]}.{count_patch(root, main) + 1}"


def resolve_release_version(root: Path = ROOT_FOLDER, main: str = MAIN_REF) -> str:
    _require_full_history(root)
    if not _on_main(root, main):
        raise VersionError(f"HEAD is not on the first-parent chain of {main}")
    return resolve_base(root)


def check_release_tag(tag: str, root: Path = ROOT_FOLDER, main: str = MAIN_REF) -> None:
    expected = f"v{resolve_release_version(root, main)}"
    if tag != expected:
        raise VersionError(f"{tag} is not the version of its commit, which resolves to {expected}")


def resolve_candidate_version(root: Path = ROOT_FOLDER, main: str = MAIN_REF) -> str:
    _require_full_history(root)
    if _is_ancestor(root, "HEAD", main):
        raise VersionError(f"HEAD is already merged into {main}; build from {main} instead")
    base = predict_merged_base(root, main)
    if _tag_exists(root, f"v{base}"):
        raise VersionError(f"v{base} is already tagged; update the branch from {main}")
    numbers = [
        int(match[4])
        for tag in _git(root, "tag", "--list", f"v{base}-rc.*").split()
        if (match := _CANDIDATE_TAG.fullmatch(tag))
    ]
    return f"{base}-rc.{max(numbers, default=0) + 1}"


def resolve_testing_version(root: Path = ROOT_FOLDER, main: str = MAIN_REF) -> str:
    _require_full_history(root)
    if _on_main(root, main):
        return resolve_base(root)
    return resolve_candidate_version(root, main)


def resolve_dev_version(root: Path = ROOT_FOLDER) -> str:
    """PEP 440 dev release with the commit as local label; never raises.

    On a feature branch the patch also counts the branch's own commits, so it is only an
    approximation of the next release; the local label is what identifies the build.
    """
    try:
        base = resolve_base(root)
        local = "g" + _git(root, "rev-parse", "--short", "HEAD")
        if _git(root, "status", "--porcelain", "--untracked-files=no"):
            local += ".dirty"
    except (OSError, ValueError, VersionError, subprocess.CalledProcessError):
        return DEV_FALLBACK
    return f"{base}.dev0+{local}"


def stale_candidate_tags(root: Path, version: str) -> list[str]:
    released = tuple(int(part) for part in version.split("."))
    return [
        tag
        for tag in _git(root, "tag", "--list", "v*-rc.*").split()
        if (match := _CANDIDATE_TAG.fullmatch(tag))
        and tuple(int(part) for part in match.groups()[:3]) <= released
    ]


_RESOLVERS = {
    "release": resolve_release_version,
    "rc": resolve_candidate_version,
    "testing": resolve_testing_version,
    "dev": resolve_dev_version,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print the version for a channel.")
    commands = parser.add_subparsers(dest="command", required=True)
    for channel in sorted(_RESOLVERS):
        commands.add_parser(channel)
    stale = commands.add_parser("stale-rc", help="List candidate tags superseded by a release.")
    stale.add_argument("version")
    check = commands.add_parser(
        "check-release", help="Require a tag to be the version of its commit."
    )
    check.add_argument("tag")
    args = parser.parse_args(argv)
    try:
        if args.command == "stale-rc":
            print("\n".join(stale_candidate_tags(ROOT_FOLDER, args.version)))
        elif args.command == "check-release":
            check_release_tag(args.tag)
        else:
            print(_RESOLVERS[args.command](ROOT_FOLDER))
    except (OSError, ValueError, VersionError, subprocess.CalledProcessError) as error:
        detail = getattr(error, "stderr", "") or error
        if args.command == "check-release":
            print(f"[ERROR] Release tag check failed: {detail}", file=sys.stderr)
        else:
            print(f"[ERROR] Cannot resolve the {args.command} version: {detail}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
