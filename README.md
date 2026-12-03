# github-workflow-tests

A minimal calculator package whose only purpose is to exercise an automated release pipeline: version resolution
from `VERSION` and the merge count, release candidates, releases, and the upload of per-platform build archives.

## Versioning

`VERSION` holds `MAJOR.MINOR`. On `main`, the patch is the number of first-parent commits since the commit that last
changed `VERSION`. A commit outside `main` resolves to the next release candidate of the version its merge would
produce: patch `0` of the new series when the branch changes `VERSION`, otherwise the patch after the tip of `main`.
`scripts/resolve_version.py` implements these rules.

| Event                                                   | Workflow                       | Tag            | Release page | Assets               |
|---------------------------------------------------------|--------------------------------|----------------|--------------|----------------------|
| Run on any branch, operating system or Python version   | **Build Artifacts for Testing** | `v1.0.3-rc.2`  | No           | Run artifacts        |
| Run on `main`                                           | **Build Artifacts for Testing** | `v1.0.3`, kept | No           | Run artifacts        |
| Merge into `main`                                       | **Tag Merge**                  | `v1.0.3`       | No           | None                 |
| Release of the tip of `main`                            | **Dispatch Release (Oficial)**           | `v1.0.3`, kept | Yes          | Attached to the page |

- Every run of **Build Artifacts for Testing** consumes a candidate number, whichever platforms it builds. The tag is
  created before the build, so a failed build also consumes its number.
- **Dispatch Release (Oficial)** removes every `-rc` tag whose version is lower than or equal to the released version.
- Release candidates are predictions: when two pull requests are open at the same time, both resolve candidates of
  the same version, and the one merged second becomes the next patch.

Pull requests must be merged with a merge commit or by squashing. A rebase merge places every commit of the branch
on the first-parent chain and advances the patch more than once.

## Version Impact

Every change is a patch, a minor or a major change. A patch leaves `VERSION` unchanged; a minor change moves it to
`X.(Y+1)`; a major change moves it to `(X+1).0`. Any other value is refused, as is a breaking change, marked by `!`
in a commit header or by a `BREAKING CHANGE:` footer, that does not bump the major.

| Layer                                   | Runs                                        | Checks                                                                  |
|-----------------------------------------|---------------------------------------------|-------------------------------------------------------------------------|
| `commit-msg` hook                       | On every commit                             | The header follows Conventional Commits: `<type>(<scope>)!: <summary>`. |
| `pre-push` hook                         | On every push                               | The branch name; the `VERSION` step and breaking changes; warns about a feature in a patch. |
| Pull request template                   | When a pull request is opened on GitHub     | Asks for exactly one of Patch, Minor and Major.                         |
| **Version and fix-type validation** workflow    | When a pull request is opened, edited or updated | The branch name; the selected impact matches the `VERSION` change. On failure, comments on the pull request with the errors. |

The hooks are installed once per clone and can be skipped with `--no-verify`; only the workflow applies to every
pull request.

The **Protect main** ruleset requires a pull request to change `main`, refuses force pushes and the deletion of
`main`, allows only merge commits and squashes, and blocks the merge until these checks pass:
`version impact`, `Lint (ruff)`, `linux (3.11) / (linux, python 3.11)` and
`linux (3.15) / (linux, python 3.15)`. A required check must report on every pull request, so neither workflow that
runs them has a paths filter. Renaming a job, or changing the Python versions of the matrix, renames its check:
update the ruleset in the same change.

When the `version impact` check of the **Version and fix-type validation** workflow fails, it posts one comment on
the pull request, titled "Version and fix-type validation failed", with the reason of each failure, how to fix it, and
links to `VERSION` and to this file. It edits that same comment on every later run, so that it reads as passed once
the issues are fixed. `scripts/report_version_check.py` writes the comment. A pull request from a fork cannot receive
comments from the workflow; its report appears in the run summary instead.

```bash
uv sync
uv run pre-commit install
```

| # | Action                                                                    | Expected result                                       |
|---|---------------------------------------------------------------------------|-------------------------------------------------------|
| 1 | `git commit -m "add stuff"`                                               | The `commit-msg` hook refuses the commit.             |
| 2 | `git commit -m "feat: add modulo"`                                        | Accepted.                                             |
| 3 | Push a branch with a `feat:` commit and `VERSION` unchanged.              | Accepted, with a warning suggesting a minor bump.     |
| 4 | Push a branch that changes `VERSION` from `1.1` to `1.3`.                 | The `pre-push` hook refuses: not a valid next step.   |
| 5 | Push a branch that changes `VERSION` from `1.1` to `2.1`.                 | Refused: a major bump resets the minor.               |
| 6 | Push a branch with a `feat!:` commit and `VERSION` changed to `1.2`.      | Refused: a breaking change requires a major bump.     |
| 7 | Open a pull request with no impact selected, or with two.                 | **Version and fix-type validation** fails.                    |
| 8 | Select Minor while `VERSION` is unchanged.                                | **Version and fix-type validation** fails.                    |
| 9 | Edit the description to select Patch.                                     | **Version and fix-type validation** runs again and passes.    |
| 10 | Push a branch named `Feature/AddModulo`.                                 | The `pre-push` hook refuses: not `<type>/<description>`. |
| 11 | Open a pull request from that branch with `--no-verify`.                 | **Version and fix-type validation** fails and comments the branch name error; the merge is blocked. |
| 12 | Fix the cause of the failure of scenario 11 or 7.                        | The check passes, the same comment reads as passed, and the merge is allowed. |

## Branch Names

Every branch other than `main` is named `<type>/<description>`. `<type>` is one of the Conventional Commits types
accepted in commit headers: `build`, `chore`, `ci`, `docs`, `feat`, `fix`, `perf`, `refactor`, `revert`, `style`,
`test`. `<description>` is lowercase kebab-case: letters, digits and single hyphens, optionally led by an issue
number, as in `feat/add-modulo` or `fix/123-division-by-zero`. `scripts/check_branch_name.py` implements the rule.

- Choose the type of the main subject of the branch. The type does not set the version impact: `VERSION` does.
- Do not name a branch after a version (`v1.2.0`, `release/1.2`): tags carry versions, and a branch with the name of
  a tag makes the reference ambiguous.
- Do not create `develop` or `release/*` branches: releases are cut from the tip of `main`.

## Local Build

```bash
uv sync
uv run python build.py
uv run pytest
```

## Test Scenarios

The tip of `main` is tagged `v1.0.1` when these scenarios start.

| #  | Action                                                                              | Expected result                                                                                           |
|----|-------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------|
| 1  | Run **Build Artifacts for Testing** on a pull request branch that keeps `VERSION`. | Tag `v1.0.2-rc.1`. A second run gives `rc.2`; a run limited to `linux` gives `rc.3`.                      |
| 2  | Start two runs on the same branch at the same time.                                 | Each run reserves a different candidate number.                                                           |
| 3  | Merge the pull request.                                                             | **Tag Merge** creates `v1.0.2` without a Release page.                                                    |
| 4  | Run **Build Artifacts for Testing** on `main`.                                      | Archives stamped `1.0.2`; no new tag.                                                                     |
| 5  | Run **Build Artifacts for Testing** on a branch that changes `VERSION` to `1.1`.   | Tag `v1.1.0-rc.1`.                                                                                        |
| 6  | Run **Build Artifacts for Testing** on a branch that is already merged.            | The run fails: the commit is already merged into `main`.                                                  |
| 7  | Dispatch **Dispatch Release (Oficial)** on `main`.                                            | Release page for `v1.0.2`, notes since `v1.0.1`, 15 archives, and every `-rc` tag up to `1.0.2` removed. |
| 8  | Repeat scenario 7.                                                                  | The run fails: `v1.0.2` already has a Release.                                                            |
| 9  | Dispatch **Dispatch Release (Oficial)** from a branch other than `main`.                      | The run fails at the "Require main" step.                                                                 |
| 10 | After every run that publishes, inspect the Actions list.                           | No separate **Publish Release (Manual)** run triggered by `release: published`.                                    |
| 11 | Create a Release by hand on the GitHub page.                                        | **Publish Release (Manual)** runs from the `release: published` event and attaches the archives.                  |
| 12 | Create a Release by hand with a tag that is not the version of its commit.             | **Publish Release (Manual)** fails at "Validate the release tag" and removes the Release and its tag. |

A Release created by hand bypasses the `main` requirement and the test matrix of **Dispatch Release (Oficial)**, but
not the version resolution: its tag must be the version its commit resolves to on `main`, which is the tag that
**Tag Merge** gave the merge. Otherwise **Publish Release (Manual)** fails before building, and removes the Release
and, for a `vX.Y.Z` tag, the tag, which would block the next **Tag Merge**.

Tags, Releases and assets are created with `GITHUB_TOKEN`, so no workflow is triggered by them. The repository
setting under Settings, Actions, General, Workflow permissions must allow workflows to request write access.
