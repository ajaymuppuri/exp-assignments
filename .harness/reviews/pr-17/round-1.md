# Review: PR #17, round 1

## Verdict

**APPROVE**: the workflow matches the harness copy byte for byte, already set `harness/review` to pending on this PR's head from Actions, passes untrusted text only through env, and parses every marker shape correctly. One suggestion, which doesn't block.

## Change map

| File | What it does now |
|---|---|
| `.github/workflows/harness-review.yml` (new) | On `pull_request` opened/reopened/synchronize: sets `harness/review` = pending on the head, unless a `<!-- harness:reviewer` review already exists for that commit. On `pull_request_review` submitted by the `OWNER` with a body starting `<!-- harness:reviewer`: parses `verdict`, `round`, `must-fix` from the first line and sets success/failure on the review's `commit_id`. Serialized per PR. |

## Flow

```mermaid
flowchart TD
  A[push / open PR] -->|pull_request| C{{concurrency group: PR number}}
  B[review submitted] -->|pull_request_review| C
  C --> D{event?}
  D -->|pull_request| E{marker review on head.sha already?}
  E -->|yes| F[skip: review run came first]
  E -->|no| G[status pending on head.sha]
  D -->|pull_request_review| H{OWNER and body starts with marker?}
  H -->|no| I[step skipped, no status]
  H -->|yes| J[parse first line: verdict, round, must-fix]
  J -->|approve| K[success: Approved in round k]
  J -->|changes-needed| L[failure: n must-fix in round k]
  J -->|needs-ajay| M[failure: Decision needed from Ajay]
  J -->|none / unknown| N[log, exit 0, status unchanged]
```

All of it is new.

## Tests

| File | Passed | Failed | Skipped |
|---|---|---|---|
| tests/app/test_events.py | 10 | 0 | 0 |
| tests/app/test_logging.py | 6 | 0 | 0 |
| tests/app/test_pages.py | 11 | 0 | 0 |
| tests/app/test_simulate.py | 4 | 0 | 0 |
| tests/test_app.py | 12 | 0 | 0 |
| tests/test_assign.py | 7 | 0 | 0 |
| tests/test_config.py | 10 | 0 | 0 |

`make test`: `60 passed, 12 warnings in 14.64s` (ruff check and format passed first). No test covers the workflow; the evidence for it is the runs below.

## What I ran

### Identical to the harness copy

```
$ git -C /home/user/agents-harness show claude/project-thread-cozoe4:plugins/harness/workflows/harness-review.yml | diff - .github/workflows/harness-review.yml && echo IDENTICAL
IDENTICAL
```

### The pending run on this PR's head

```
$ gh api "repos/ajaymuppuri/exp-assignments/actions/runs?branch=claude/project-thread-cozoe4"
50486975594  harness-review  pull_request  completed  success  84c80641...
$ gh api .../actions/jobs/155781037801/logs   (trimmed)
Statuses: write
PullRequests: read
SHA: 84c80641645011005cb0936f92d413dd4c2055da
{"state":"pending","description":"Waiting for the harness reviewer","context":"harness/review","creator":{"login":"github-actions[bot]"...}}
$ gh api repos/ajaymuppuri/exp-assignments/commits/84c8064.../status
harness/review  pending  Waiting for the harness reviewer
```

So a `pull_request` run on a same-repo PR gets `statuses: write` and the write succeeds (no 403 from Actions).

### The marker parsing, run in a shell with the workflow's own lines

```
round=1 verdict=changes-needed must-fix=2 (+ "verdict=approve" on line 2) -> failure | 2 must-fix in round 1
round=2 verdict=approve must-fix=0, CRLF line ending                    -> success | Approved in round 2
verdict=approve (hand approval, no round)                                -> success | Approved
round=3 verdict=needs-ajay must-fix=1                                    -> failure | Decision needed from Ajay
round=1 (no verdict)                                                     -> skip    | no verdict
round=1 verdict=$(id) must-fix=1                                         -> skip    | no verdict
```

### Repo facts

```
owner.type: User   private: false   default_branch: main
```

For a user-owned repo, a review posted by the owner's account has `author_association` `OWNER`, so the condition matches the harness agents and Ajay and nobody else.

### End to end

Checked after this review is posted: the run triggered by the review, and the `harness/review` status on this review's commit. The result is in the reviewer's final report (it can't be in this file, which is committed before the review exists).

## Acceptance criteria

| Criterion | | Evidence |
|---|---|---|
| Sets harness/review to pending on each new commit unless already reviewed | ✅ | "The pending run on this PR's head"; skip logic at lines 38-41 |
| Sets success/failure from the verdict marker of an owner-posted review, on that review's commit, with the given descriptions | ✅ | "The marker parsing"; `SHA: github.event.review.commit_id` (line 53); end-to-end check after posting |
| Ignores reviews without the marker or without a verdict | ✅ | step `if` (lines 46-49); "The marker parsing" rows 5 and 6 |
| Runs serialized per PR | ✅ | `concurrency` (lines 22-24), keyed on `github.event.pull_request.number`, which both events carry |
| Identical to plugins/harness/workflows/harness-review.yml on the harness branch | ✅ | "Identical to the harness copy" |

## Security

- The review body reaches the shell only as `$BODY` (env), never inside `${{ }}` in `run:`. The only `${{ }}` in `run:` blocks: none; all are in `env:`. `head.sha`, `commit_id`, PR number and repo name are GitHub-generated.
- The `if:` uses `github.event.review.body` in an expression, not a shell: safe.
- Values written to the status are fixed strings plus digits (`[0-9]+`) only; a malicious verdict like `$(id)` doesn't match the case and is skipped.
- Permissions are least-privilege: `statuses: write`, `pull-requests: read`. No checkout, no third-party actions.
- Fork PRs would get a read-only token and the pending write would fail; the harness doesn't use forks.

## Findings

### must-fix

None.

### suggestion

1. `.github/workflows/harness-review.yml` line 22-24: GitHub's concurrency keeps at most one *pending* run per group and cancels the older pending one when a newer run queues, even with `cancel-in-progress: false`. Every review event on the PR (including each reply to a review thread, which GitHub delivers as a `pull_request_review` submitted) queues a run in the same group. So: push run in progress, verdict run queued, then any other review or push on the PR within those seconds cancels the verdict run, and the status stays pending. It fails safe (merge stays blocked) and the reviewer checks that its status took, but it would be a confusing failure. A fix: move `concurrency` to the job and give the job an `if:` that lets through only `pull_request` events and owner reviews whose body starts with the marker, so unrelated reviews and replies never enter the group (and don't start a runner). A run of a quick follow-up push can still cancel a queued verdict, but that commit is no longer the head.
2. Line 39-41: the "already reviewed" check counts any marker review on the commit, not only the owner's. The repo is public, so anyone can post a review; one starting with `<!-- harness:reviewer` on a new head before its pending run starts would suppress the pending status. The commit then has no `harness/review` at all, which still blocks a required check, so this fails safe too. Adding `and .author_association == "OWNER"` to the jq select makes it match the verdict step.

### design-question

None.

## Not checked

- The verdict run before posting this review: it can only run once a marker review exists. The end-to-end result is in the final report.
- The interaction with the ruleset (that a `github-actions[bot]` status satisfies the required `harness/review` check with "any source"): needs the repo's ruleset settings, which I can't read here.
- The concurrency cancellation in suggestion 1 is from GitHub's documented behaviour, not reproduced.
