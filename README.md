# github-workflow-tests

A minimal calculator package whose only purpose is to exercise an automated release pipeline: version resolution
from `VERSION` and the merge count, release candidates, releases, and the upload of per-platform build archives.

## Versioning

`VERSION` holds `MAJOR.MINOR`. The patch is the number of first-parent commits on `main` since the commit that last
changed `VERSION`, which is computed by `scripts/resolve_version.py`.

| Channel     | Tag           | Stamped version       | Workflow                                                |
|-------------|---------------|-----------------------|---------------------------------------------------------|
| Release     | `v1.0.3`      | `1.0.3`               | `create-release.yml`, from `main`                       |
| Pre-release | `v1.0.3-rc.2` | `1.0.3-rc.2`          | `run-pre-release.yml`, from `main` with `all` and `all` |
| Development | none          | `1.0.3.dev0+g1a2b3c4` | `build.py` locally, or any other pre-release dispatch   |

Pull requests must be merged with a merge commit or by squashing. A rebase merge places every commit of the branch
on the first-parent chain and advances the patch more than once.

## Local Build

```bash
uv sync
uv run python build.py
uv run pytest
```

## Test Scenarios

The commit that introduces `VERSION` on `main` resolves to patch `0`.

| # | Action                                                                     | Expected result                                                        |
|---|----------------------------------------------------------------------------|------------------------------------------------------------------------|
| 1 | Dispatch **Dispatch Pre Release** on `main` with `all` and `all`.          | Tag `v1.0.0-rc.1`, a pre-release, and 15 archives attached to it.      |
| 2 | Repeat scenario 1.                                                         | Tag `v1.0.0-rc.2`.                                                     |
| 3 | Dispatch **Dispatch Release** on `main`.                                   | Tag `v1.0.0`, marked as the latest release, with 15 archives.          |
| 4 | Repeat scenario 3, then dispatch a pre-release with `all` and `all`.       | Both runs fail: `v1.0.0` is already released.                          |
| 5 | Merge a pull request, then repeat scenarios 1 and 3.                       | Tags `v1.0.1-rc.1` and `v1.0.1`.                                       |
| 6 | Merge a pull request that changes `VERSION` to `1.1`, then dispatch an rc. | Tag `v1.1.0-rc.1`.                                                     |
| 7 | Dispatch a pre-release with `os` set to `linux`, or from another branch.   | A development version naming the commit; no tag and no Release.       |
| 8 | Dispatch a release from a branch other than `main`.                        | The run fails at the "Require main" step.                              |
| 9 | After every dispatch that publishes, inspect the Actions list.             | No separate **Publish Release** run triggered by `release: published`. |
| 10 | Before releasing `X.Y.Z`, the version the next release resolves to, create a Release by hand on the GitHub page with the new tag `vX.Y.Z-rc.9` targeting a branch other than `main`; then dispatch an rc. | **Publish Release** runs from the `release: published` event and attaches 15 archives stamped `X.Y.Z-rc.9`. The next rc resolves to `X.Y.Z-rc.10`. |

A Release created by hand bypasses the version resolution, the `main` requirement and the test matrix: its tag is
taken as the version, and any `vX.Y.Z` or `vX.Y.Z-rc.N` tag it creates is counted by later dispatches.

Tags, Releases and assets are created with `GITHUB_TOKEN`. The repository setting under Settings, Actions, General,
Workflow permissions must allow workflows to request write access.
