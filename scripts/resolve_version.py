"""Single source of the package version for releases, pre-releases and local builds.

`VERSION` holds the MAJOR.MINOR series. The patch is the number of commits on the first-parent
chain of HEAD since the commit that last changed `VERSION`; on `main`, every first-parent commit
is a pull request merge, so the patch counts the merges of the series and the merge that bumps
`VERSION` resolves to patch 0.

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
DEV_FALLBACK = "0.0.0.dev0"

_SERIES = re.compile(r"(\d+)\.(\d+)")


class VersionError(RuntimeError):
    pass


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True)
    return result.stdout.strip()


def read_series(root: Path) -> tuple[int, int]:
    text = (root / SERIES_FILE).read_text(encoding="utf-8").strip()
    match = _SERIES.fullmatch(text)
    if match is None:
        raise VersionError(f"{SERIES_FILE} must hold MAJOR.MINOR, found {text!r}")
    return int(match[1]), int(match[2])


def count_patch(root: Path) -> int:
    # --first-parent makes a merge commit count as the change to VERSION, so the anchor is the
    # merge on main rather than the feature-branch commit it brought in.
    anchor = _git(root, "log", "-1", "--first-parent", "--format=%H", "--", SERIES_FILE)
    if not anchor:
        raise VersionError(f"{SERIES_FILE} is not committed")
    return int(_git(root, "rev-list", "--count", "--first-parent", f"{anchor}..HEAD"))


def resolve_base(root: Path) -> str:
    major, minor = read_series(root)
    return f"{major}.{minor}.{count_patch(root)}"


def _require_full_history(root: Path) -> None:
    if _git(root, "rev-parse", "--is-shallow-repository") == "true":
        raise VersionError("a shallow clone cannot count the patch; fetch the full history")


def _tag_exists(root: Path, tag: str) -> bool:
    return bool(_git(root, "tag", "--list", tag))


def resolve_release_version(root: Path = ROOT_FOLDER) -> str:
    _require_full_history(root)
    base = resolve_base(root)
    if _tag_exists(root, f"v{base}"):
        raise VersionError(f"v{base} is already released; nothing was merged since")
    return base


def resolve_prerelease_version(root: Path = ROOT_FOLDER) -> str:
    base = resolve_release_version(root)
    candidate = re.compile(rf"v{re.escape(base)}-rc\.(\d+)")
    numbers = [
        int(match[1])
        for tag in _git(root, "tag", "--list", f"v{base}-rc.*").split()
        if (match := candidate.fullmatch(tag))
    ]
    return f"{base}-rc.{max(numbers, default=0) + 1}"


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


_RESOLVERS = {
    "release": resolve_release_version,
    "rc": resolve_prerelease_version,
    "dev": resolve_dev_version,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print the version for a channel.")
    parser.add_argument("channel", choices=sorted(_RESOLVERS))
    args = parser.parse_args(argv)
    try:
        print(_RESOLVERS[args.channel](ROOT_FOLDER))
    except (OSError, VersionError, subprocess.CalledProcessError) as error:
        detail = getattr(error, "stderr", "") or error
        print(f"[ERROR] Cannot resolve the {args.channel} version: {detail}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
