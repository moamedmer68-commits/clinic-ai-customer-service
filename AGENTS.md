# Repository Git workflow

Before editing files and again before committing, run `git branch --show-current`
and `git status --short --branch`. Verify that the active branch matches the
task. If it does not, create or switch to the appropriate branch first.
Preserve existing staged, unstaged and untracked work. If switching would
overwrite user changes, stop and ask how to proceed.

## Branch names

Never implement features directly on `main`. Give each feature, bug fix and
significant refactoring its own dedicated branch. Use the following names
with short, lowercase, hyphenated descriptions.

| Work | Branch |
| --- | --- |
| Planning and specifications | `planning/<description>` |
| Feature implementation | `feature/<feature-id>-<feature-name>` |
| Bug fix | `fix/<issue-description>` |
| Refactoring | `refactor/<description>` |
| Design | `design/<description>` |
| Tests | `test/<description>` |
| Maintenance | `chore/<description>` |
| Urgent fix | `hotfix/<description>` |

## Commits and integration

- Avoid unrelated edits. Stage only the files or hunks for the current change.
  Review `git diff --cached` before committing. Never discard user changes.
- Keep secrets, credentials, local environment files, virtual environments,
  caches and runtime data out of commits.
- Use Conventional Commits, for example `docs: record branching rules`.
  Keep each commit focused and separate logically independent changes.
- Never force push or automatically merge into `main`.
- Never delete a local or remote branch without explicit user approval.
