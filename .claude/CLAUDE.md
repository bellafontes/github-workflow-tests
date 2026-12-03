## Workflow & Execution Rules

1. **Prior Approval:** ALWAYS present proposed code and wait for the user's explicit confirmation before
   writing/modifying files.
2. **No Autonomous Formatting/Testing:**
    - DO NOT run `ruff` or `pytest` autonomously. The user will handle linting and testing manually on Windows.
    - Write tests ONLY when explicitly asked.
3. **Mandatory RTK Wrapper for ALL Terminal Commands:**
   - **UNIVERSAL RULE:** You MUST prefix EVERY terminal/bash execution with `rtk`. Running raw, un-wrapped shell
     commands is strictly prohibited.
   - **Execution Pattern:** `rtk <command> [args...]`
   - **Common Operations:**
      - Python / Testing: `rtk uv run pytest`, `rtk python -m ...`
      - Linting / Tooling: `rtk ruff check .`, `rtk ruff format`
      - Git: `rtk git status`, `rtk git diff`, `rtk git log`, `rtk git add`
      - File & Log Inspection: `rtk read <file>`, `rtk grep <pattern>`, `rtk cat <file>`
   - **Fallback:** If a command fails specifically due to `rtk` wrapper incompatibility, report the error before
     attempting to run it unwrapped.
4. **Isolated Per-Version Virtual Environments:**
   - Every test run or analysis, when requested under rule 2, MUST execute inside a uv-managed virtual environment
     dedicated to a specific Python version. The global interpreter and the default `.venv` MUST NOT be used.
   - Environments live at the repository root, one per version allowed by `requires-python` in `pyproject.toml`:
     - `.venv-py311` (Python 3.11)
     - `.venv-py312` (Python 3.12)
     - `.venv-py313` (Python 3.13)
     - `.venv-py314` (Python 3.14)
     - `.venv-py315` (Python 3.15)
   - Every project-aware `uv` command (`uv sync`, `uv run`, and similar) MUST pass `--active`, so that uv targets
     the activated environment instead of silently creating or reusing the default `.venv`. The target
     environment MUST be activated (or `VIRTUAL_ENV` set to it) in the same command invocation.
   - Creation: `rtk uv venv .venv-py3XX --python 3.XX`, followed by
     `VIRTUAL_ENV=.venv-py3XX rtk uv sync --active` (installs the `dev` dependency group).
   - Execution: `VIRTUAL_ENV=.venv-py3XX rtk uv run --active pytest` or
     `VIRTUAL_ENV=.venv-py3XX rtk uv run --active ruff check .`. On Windows, activate with
     `.venv-py3XX\Scripts\activate` before running `uv run --active`.
   - A change is only considered validated once it has been checked against all five environments, unless the user
     restricts the scope to specific versions.
5. **Documentation Synchronization:**
   - Whenever a change affects behavior, structure, configuration, or interfaces that are documented, the affected
     documentation MUST be updated in the same piece of work. This covers `README.md` and
     `.github/pull_request_template.md`.
   - Before editing any documentation, identify the affected files, present the proposed changes, and wait for the
     user's explicit authorization. Rule 1 applies to documentation exactly as it does to code.
   - When a change affects documentation that is out of scope for the current task, report the affected files and
     sections instead of editing them silently.

## Versioning & Git Rules (Non-Negotiable)

The `README.md` sections "Versioning", "Version Impact" and "Branch Names" are the source of truth. The hooks
(`commit-msg`, `pre-push`) and the **Version and fix-type validation** workflow enforce them; never bypass them with
`--no-verify`.

1. **Branch Names:**
    - Every branch other than `main` MUST be named `<type>/<description>`, where `<type>` is one of `build`,
      `chore`, `ci`, `docs`, `feat`, `fix`, `perf`, `refactor`, `revert`, `style`, `test`, and `<description>` is
      lowercase kebab-case (letters, digits, single hyphens), optionally led by an issue number:
      `feat/add-modulo`, `fix/123-division-by-zero`.
    - Choose the type of the main subject of the branch: a branch whose commits are `ci:` is `ci/...`, not `feat/...`.
    - One branch, one subject. Propose separate branches when a request mixes unrelated changes.
    - NEVER name a branch after a version (`v1.2.0`, `1.2`, `release/1.2`), and NEVER create `develop` or
      `release/*` branches: tags carry versions and releases are cut from the tip of `main`.
    - NEVER commit directly to `main`. Before the first commit of a task on `main`, propose a branch name and create
      it once the user confirms.
    - The rule lives in `scripts/check_branch_name.py`, which takes the types from
      `scripts/check_commit_message.py`. Change both together, along with `README.md` and this file.
2. **Commit Messages:** Conventional Commits headers, `<type>(<scope>)!: <summary>`, with the types above. Mark a
   breaking change with `!` or a `BREAKING CHANGE:` footer.
3. **Version Impact:**
    - `VERSION` holds `MAJOR.MINOR`; the patch is computed, never written.
    - Patch: `VERSION` unchanged. Minor: `X.Y` to `X.(Y+1)`. Major: `X.Y` to `(X+1).0`. Any other step is refused.
    - A breaking change requires a major bump. A `feat:` commit normally calls for a minor bump; ask the user
      before leaving `VERSION` unchanged.
    - The pull request description selects exactly one of Patch, Minor and Major, matching the `VERSION` change.
4. **Tags & Releases:** NEVER create, move, or delete `vX.Y.Z` or `vX.Y.Z-rc.N` tags or GitHub Releases by hand.
   The workflows own them, and a tag created by hand is counted by later version resolutions.
5. **Merging:** Pull requests are merged with a merge commit or by squashing, never by rebase. NEVER push with
   `--force` or `-f`.

## Critical Technical Constraints (Non-Negotiable)

1. **Script Output & Exit Codes:**
    - Scripts under `scripts/` report failures as one `[ERROR]` message, and advice as `[WARNING]`, on stderr, then
      exit with a non-zero code. NEVER let a stack trace reach the user or a workflow log for an expected failure;
      catch it and report it in that format.
    - Hooks and workflows call scripts as modules from the repository root: `python -m scripts.<name>`.
    - Workflow files under `.github/workflows/` are named `pipeline-<name>.yml` when they are reusable and run only
      through `workflow_call`, and `run-<name>.yml` when an event triggers them (`push`, `pull_request`, `release`,
      `workflow_dispatch`). The file name does not change the check names: those come from the job `name`, and a
      required check renamed there must be renamed in the **Protect main** ruleset as well.
2. **Architecture & Standards:**
    - Python 3.11 through 3.15 standards.
    - Follow SOLID principles, Protocol interfaces, and Strategy patterns where they simplify the code.
    - Reuse what exists: `ROOT_FOLDER`, `MAIN_REF`, `VersionError` and `read_series` from
      `scripts/resolve_version.py`; `TYPES` from `scripts/check_commit_message.py`.
3. **Code Style & Documentation:**
    - DO NOT write trivial comments or docstrings. Assume a Senior Developer audience.
    - Comment ONLY to explain highly complex architectural concepts.
    - Ruff settings in `pyproject.toml` apply: line length 100.
4. **Formal English For Everything Written Down:**
    - EVERYTHING that lands in the repository or on GitHub MUST be written in formal English: code and identifiers,
      comments, docstrings, Markdown files, commit messages, branch names, PR titles and bodies, issue titles and
      bodies, review comments, and release notes.
    - Formal register: complete sentences, no slang, no chat voice, no emoji in prose.
    - This holds regardless of the language of the conversation. The chat may be in Portuguese; anything persisted to
      the repo or published to GitHub is English.
5. **No Private Data:** NEVER write company names, internal project names, issue tracker ids or URLs, account ids,
   tokens, or personal data into any file, commit, or pull request.

## Delegation Rules

1. **Agents and Skills:** Every creation or modification of a file under `.claude/agents/` or `.claude/skills/` MUST
   be delegated to the `agent-architect` subagent. Never write or edit these files directly.
