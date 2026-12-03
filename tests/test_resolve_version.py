import os
import subprocess
from pathlib import Path

import pytest

from scripts.resolve_version import (
    VersionError,
    resolve_candidate_version,
    resolve_dev_version,
    resolve_release_version,
    resolve_testing_version,
    stale_candidate_tags,
)


_IDENTITY = {
    "GIT_AUTHOR_NAME": "test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        env={**os.environ, **_IDENTITY},
    )
    return result.stdout.strip()


def commit(root: Path, name: str, series: str | None = None) -> None:
    (root / f"{name}.txt").write_text(name, encoding="utf-8")
    if series is not None:
        (root / "VERSION").write_text(f"{series}\n", encoding="utf-8")
    git(root, "add", ".")
    git(root, "commit", "-m", name)


def open_branch(root: Path, name: str, series: str | None = None) -> None:
    git(root, "checkout", "-q", "-b", name, "main")
    commit(root, name, series)


def merge(root: Path, name: str) -> None:
    git(root, "checkout", "-q", "main")
    git(root, "merge", "--no-ff", "-m", f"Merge {name}", name)


def merge_branch(root: Path, name: str, series: str | None = None) -> None:
    open_branch(root, name, series)
    merge(root, name)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q", "-b", "main")
    commit(tmp_path, "start", series="1.0")
    return tmp_path


def test_release_counts_merges_since_series_change(repo):
    assert resolve_release_version(repo, "main") == "1.0.0"
    merge_branch(repo, "first")
    merge_branch(repo, "second")
    assert resolve_release_version(repo, "main") == "1.0.2"


def test_release_refuses_commit_off_main(repo):
    open_branch(repo, "feature")
    with pytest.raises(VersionError):
        resolve_release_version(repo, "main")


def test_candidate_predicts_next_merge(repo):
    merge_branch(repo, "first")
    open_branch(repo, "feature")
    assert resolve_candidate_version(repo, "main") == "1.0.2-rc.1"
    git(repo, "tag", "v1.0.2-rc.1")
    assert resolve_candidate_version(repo, "main") == "1.0.2-rc.2"


def test_candidate_follows_main(repo):
    open_branch(repo, "feature")
    merge_branch(repo, "other")
    git(repo, "checkout", "-q", "feature")
    assert resolve_candidate_version(repo, "main") == "1.0.2-rc.1"


def test_candidate_of_series_bump_is_patch_zero(repo):
    merge_branch(repo, "first")
    open_branch(repo, "feature", series="1.1")
    assert resolve_candidate_version(repo, "main") == "1.1.0-rc.1"


def test_stale_branch_takes_series_from_main(repo):
    open_branch(repo, "feature")
    merge_branch(repo, "bump", series="1.1")
    git(repo, "checkout", "-q", "feature")
    assert resolve_candidate_version(repo, "main") == "1.1.1-rc.1"


def test_candidate_refuses_merged_commit(repo):
    merge_branch(repo, "feature")
    git(repo, "checkout", "-q", "feature")
    with pytest.raises(VersionError):
        resolve_candidate_version(repo, "main")


def test_testing_channel_picks_final_or_candidate(repo):
    merge_branch(repo, "first")
    assert resolve_testing_version(repo, "main") == "1.0.1"
    open_branch(repo, "feature")
    assert resolve_testing_version(repo, "main") == "1.0.2-rc.1"


def test_stale_candidate_tags(repo):
    for tag in ("v1.0.1-rc.1", "v1.0.2-rc.3", "v1.1.0-rc.1", "v1.0.2"):
        git(repo, "tag", tag)
    assert sorted(stale_candidate_tags(repo, "1.0.2")) == ["v1.0.1-rc.1", "v1.0.2-rc.3"]


def test_dev_version_names_commit(repo):
    assert resolve_dev_version(repo).startswith("1.0.0.dev0+g")
