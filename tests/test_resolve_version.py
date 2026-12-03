import os
import subprocess
from pathlib import Path

import pytest

from scripts.resolve_version import (
    VersionError,
    resolve_dev_version,
    resolve_prerelease_version,
    resolve_release_version,
)


_IDENTITY = {
    "GIT_AUTHOR_NAME": "test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}


def git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args], cwd=root, check=True, capture_output=True, env={**os.environ, **_IDENTITY}
    )


def merge_branch(root: Path, name: str, series: str | None = None) -> None:
    git(root, "checkout", "-b", name)
    (root / f"{name}.txt").write_text(name, encoding="utf-8")
    if series is not None:
        (root / "VERSION").write_text(f"{series}\n", encoding="utf-8")
    git(root, "add", ".")
    git(root, "commit", "-m", name)
    git(root, "checkout", "main")
    git(root, "merge", "--no-ff", "-m", f"Merge {name}", name)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-b", "main")
    (tmp_path / "VERSION").write_text("1.0\n", encoding="utf-8")
    git(tmp_path, "add", "VERSION")
    git(tmp_path, "commit", "-m", "Start series")
    return tmp_path


def test_series_commit_is_patch_zero(repo):
    assert resolve_release_version(repo) == "1.0.0"


def test_patch_counts_merges_only(repo):
    merge_branch(repo, "first")
    merge_branch(repo, "second")
    assert resolve_release_version(repo) == "1.0.2"


def test_release_candidates_increase(repo):
    assert resolve_prerelease_version(repo) == "1.0.0-rc.1"
    git(repo, "tag", "v1.0.0-rc.1")
    assert resolve_prerelease_version(repo) == "1.0.0-rc.2"


def test_released_version_is_refused(repo):
    git(repo, "tag", "v1.0.0")
    with pytest.raises(VersionError):
        resolve_release_version(repo)
    with pytest.raises(VersionError):
        resolve_prerelease_version(repo)


def test_series_bump_resets_patch(repo):
    merge_branch(repo, "fix")
    merge_branch(repo, "feature", series="1.1")
    assert resolve_release_version(repo) == "1.1.0"


def test_dev_version_names_commit(repo):
    assert resolve_dev_version(repo).startswith("1.0.0.dev0+g")
