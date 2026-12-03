"""Write the pull request comment that reports the branch name and version impact checks."""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path


MARKER = "<!-- version-impact-report -->"
TITLE = "Version and fix-type validation"
_REASON = re.compile(r"^\[ERROR\] (?:Version check failed: )?(.+)$", re.MULTILINE)


def _reason(path: Path) -> str | None:
    found = _REASON.search(path.read_text(encoding="utf-8")) if path.is_file() else None
    return html.escape(found.group(1).rstrip("."), quote=False) if found else None


def build_report(branch_error: Path, version_error: Path, blob_url: str) -> str:
    readme = f"{blob_url}/README.md"
    sections = []
    if reason := _reason(version_error):
        sections.append(
            "Merge is blocked because the version does not match the declared change.\n\n"
            f"**Reason:** {reason}.\n\n"
            "**How to fix:**\n"
            f"1. Update the [VERSION]({blob_url}/VERSION) file or adjust the declared change "
            "in the PR description.\n"
            "2. Push a new commit or edit the PR description — the check runs automatically.\n\n"
            f"See [Version Impact]({readme}#version-impact) in [README.md]({readme})."
        )
    if reason := _reason(branch_error):
        sections.append(
            "Merge is blocked because the branch name does not follow the naming convention.\n\n"
            f"**Reason:** {reason[0].lower()}{reason[1:]}.\n\n"
            "**How to fix:**\n"
            f"1. Create a branch named as described in [Branch Names]({readme}#branch-names) in "
            f"[README.md]({readme}), for example `feat/add-modulo`, and push it.\n"
            "2. Open a new pull request from that branch and close this one."
        )
    if not sections:
        return f"{MARKER}\n### {TITLE} passed\n\nThe issues reported earlier are resolved.\n"
    return f"{MARKER}\n### {TITLE} failed\n\n" + "\n\n---\n\n".join(sections) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the version check report.")
    parser.add_argument("--branch-error", type=Path, required=True)
    parser.add_argument("--version-error", type=Path, required=True)
    parser.add_argument("--blob-url", required=True, help="Base URL of the files at the PR head.")
    args = parser.parse_args(argv)
    sys.stdout.write(build_report(args.branch_error, args.version_error, args.blob_url))
    return 0


if __name__ == "__main__":
    sys.exit(main())
