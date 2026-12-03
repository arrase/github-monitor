---
name: github-monitor
description: >-
  Query monitored GitHub repositories for open pull requests and unanswered issues
  via `github-monitor status --json`, and review or update repositories on request
  using the GitHub CLI (`gh`). Use when the user asks which projects have open PRs
  or issues, wants a status check across their repositories, or asks to update all
  monitored repositories.
---

# GitHub Monitor

Check pending pull requests and unanswered issues across all repositories configured
in `github-monitor`, and act on them remotely via `gh` when requested.

## Prerequisites

- `github-monitor` installed in `PATH` with `~/.config/github-monitor/config.toml` configured.
- `gh` (GitHub CLI) authenticated (`gh auth status`) when inspecting, merging, or updating PRs and issues.

## 1. Query Pending Activity

Run:

```sh
github-monitor status --json
```

Each entry in the returned JSON array has:
- `repo`: `"owner/name"`
- `pull_requests`: open pull requests (`number`, `title`, `url`)
- `issues`: open issues awaiting a maintainer reply (`number`, `title`, `url`)
- `error`: error message if the repository could not be queried (empty string on success)

Present a concise per-repository summary listing open PRs, unanswered issues, and any errors. If the user only asked for status, stop here.

## 2. Update Repositories (When Requested)

Work **remote-first with `gh`** using `--repo <owner/name>` so no local checkout is needed for routine updates.

### Pull Requests

For each open PR, inspect metadata and CI status:

```sh
gh pr view <number> --repo <owner/name> --json number,title,author,mergeable,mergeStateStatus,isDraft,headRefName,baseRefName,url
gh pr checks <number> --repo <owner/name>
```

Apply these rules:

1. **Dependabot PRs** (`author.login` is `app/dependabot` or `dependabot[bot]`):
   - **Draft**: skip and report.
   - **All checks passing and `mergeable == "MERGEABLE"`**: inspect `gh pr diff <number> --repo <owner/name>` briefly for surprises, then auto-merge with `gh pr merge <number> --repo <owner/name> --merge` (or the repository's allowed merge method if merge commits are disabled).
   - **Merge conflict (`mergeable == "CONFLICTING"`)**: ask Dependabot to rebase remotely first via `gh pr comment <number> --repo <owner/name> --body "@dependabot rebase"` and report that a rebase was requested.
   - **Failing checks**: inspect failed logs (`gh run view <run-id> --log-failed --repo <owner/name>`); report the failure and ask before making code edits or pushing fixes.
2. **All other PRs (human-authored or non-Dependabot)**:
   - Review `gh pr diff <number> --repo <owner/name>` and `gh pr checks <number> --repo <owner/name>`, summarize findings, and **ask for user confirmation** before merging, requesting changes, or pushing commits.

### Unanswered Issues

Inspect with `gh issue view <number> --repo <owner/name> --comments`. Summarize the issue and **ask for user confirmation** before posting comments, closing issues, or opening fix PRs.

### Fallback When Code Changes or Manual Conflict Resolution Are Required

Only check out code if a task genuinely requires editing files, running local tests, or resolving a conflict that cannot be handled remotely (and after confirming with the user):

1. If the current working directory is already a git clone whose `origin` remote matches `<owner/name>` and has a clean working tree, work there.
2. Otherwise, clone into a fresh temporary directory:
   ```sh
   tmp_dir=$(mktemp -d)
   gh repo clone <owner/name> "$tmp_dir"
   ```
   Check out the PR (`gh pr checkout <number>`), resolve conflicts or apply fixes, run the project's test suite, push the branch, and remove `$tmp_dir` when finished.

## 3. Final Summary

End with a concise summary table showing each repository checked, actions taken (merged, rebase requested, fixed), and items still needing user input.
