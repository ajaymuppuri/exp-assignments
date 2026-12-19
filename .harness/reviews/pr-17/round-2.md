# Review: PR #17, round 2

## Verdict

**APPROVE**: 6f76a3f applies both round-1 suggestions correctly. The job-level `if` keeps non-marker reviews and thread replies out of the concurrency group (they now end as skipped runs with no runner), the "already reviewed" jq counts only OWNER marker reviews, the workflow is still byte-identical to the harness copy, and `make test` passes. No findings.

## Change map

| File | What it does now |
|---|---|
| `.github/workflows/harness-review.yml` | Job `status` runs only for `pull_request` events and for `pull_request_review` events from the `OWNER` whose body starts with `<!-- harness:reviewer`; everything else is skipped before a runner or concurrency slot. Job-level `concurrency` (group `harness-review-<pr>`, no cancel-in-progress) serializes what's left. On a push: pending on the head unless an OWNER marker review already exists for it. On a marker review: success/failure from the verdict on the review's `commit_id`. |

## Flow

```mermaid
flowchart TD
  A[push / open PR] -->|pull_request| F{job if}
  B[review or thread reply] -->|pull_request_review| F
  F -->|"NEW: not OWNER, or no marker"| S[job skipped: no runner, no concurrency slot]
  F -->|pull_request, or OWNER marker review| C{{"NEW: job-level concurrency harness-review-PR"}}
  C --> D{event?}
  D -->|pull_request| E{"OWNER marker review on head.sha? (NEW: OWNER only)"}
  E -->|yes| X[skip: already reviewed]
  E -->|no| G[status pending on head.sha]
  D -->|pull_request_review| J[parse first line: verdict, round, must-fix]
  J -->|approve| K[success: Approved in round k]
  J -->|changes-needed| L[failure: n must-fix in round k]
  J -->|needs-ajay| M[failure: Decision needed from Ajay]
  J -->|none / unknown| N[log, exit 0, status unchanged]
```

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

`make test`: `60 passed, 12 warnings in 13.28s` (ruff check and format passed first). No test covers the workflow; the evidence is the runs below. (The one `ERROR app.main:main.py:52` line in `-rA` output is captured log text, not a test error.)

## What I ran

### Diff since round 1

```
$ git diff 6ba89d9 6f76a3f --stat
 .github/workflows/harness-review.yml | 25 ++++++++++++++-----------
```
Workflow-level `concurrency` removed; job gets `if:` (pull_request, or OWNER + marker) and the same `concurrency` block; verdict step's `if` reduced to `github.event_name == 'pull_request_review'`; jq gains `.author_association == \"OWNER\"`.

### Identical to the harness copy

```
$ git -C /home/user/agents-harness show claude/project-thread-cozoe4:plugins/harness/workflows/harness-review.yml | diff - .github/workflows/harness-review.yml && echo IDENTICAL
IDENTICAL
$ git -C /home/user/agents-harness ls-remote origin claude/project-thread-cozoe4
5cd6d60...  refs/heads/claude/project-thread-cozoe4   (= agents-harness PR #4 head, open)
```

### YAML

```
$ python3 -c "import yaml; d=yaml.safe_load(open('.github/workflows/harness-review.yml')); ..."
if: "github.event_name == 'pull_request' || (github.event.review.author_association == 'OWNER' &&\n startsWith(github.event.review.body, '<!-- harness:reviewer'))"
concurrency: {'group': 'harness-review-${{ github.event.pull_request.number }}', 'cancel-in-progress': False}
on: pull_request [opened, reopened, synchronize]; pull_request_review [submitted]
```
The `>-` folded scalar keeps the parentheses intact; `actionlint` isn't installed here.

### The jq, against the live reviews API and a fixture

```
$ SHA=6ba89d9... -> 1   (round-1 OWNER marker review)
$ SHA=6f76a3f... -> 0
$ fixture: [{commit x, NONE, marker body}, {commit x, OWNER, "hi"}], SHA=x -> 0
```
The escaped quotes survive the shell double-quoting: the Actions log shows the expanded filter `select(.commit_id == "$SHA" and .author_association == "OWNER" and ...)`.

### The pending run on 6f76a3f

```
$ gh api ".../actions/runs?branch=claude/project-thread-cozoe4"
50487428715  harness-review  pull_request  completed  success  6f76a3f  12:28:53Z
50487428725  CI              pull_request  completed  success  6f76a3f  12:28:53Z
$ gh api .../actions/jobs/155782422653/logs   (trimmed)
Statuses: write / PullRequests: read
SHA: 6f76a3f5dffc01096a360ed9e075c9437e233b03
{"state":"pending","description":"Waiting for the harness reviewer","context":"harness/review","creator":{"login":"github-actions[bot]"}}
```

### Thread replies produce skipped runs

My two `Resolved:` replies (12:30:12Z) are `pull_request_review` events without a verdict marker:
```
50487555456  pull_request_review  completed  skipped  6f76a3f  12:30:12Z
50487557087  pull_request_review  completed  skipped  6f76a3f  12:30:13Z
$ gh api .../actions/runs/50487557087/jobs
status  skipped  runner_name=""  started 12:30:14Z  completed 12:30:13Z
$ gh api .../commits/6f76a3f/status   -> harness/review pending "Waiting for the harness reviewer" (unchanged)
```
No runner was assigned. GitHub evaluates a job's `if` before the job is queued, and job-level `concurrency` applies only to a job that is queued, so a skipped job never holds or takes the group's pending slot. (Before 6f76a3f the group was workflow-level, which every run enters before any job `if` is looked at.)

### End to end

The verdict run for this review is checked after posting it (this file is committed before the review exists); the result is in the reviewer's final report.

## Acceptance criteria

| Criterion | | Evidence |
|---|---|---|
| Sets harness/review to pending on each new commit unless already reviewed | ✅ | "The pending run on 6f76a3f" |
| "Already reviewed" counts only the owner's marker reviews (round-1 suggestion 2) | ✅ | "The jq, against the live reviews API and a fixture" |
| Sets success/failure from an owner marker review's verdict on that review's commit | ✅ | round 1 run 50487340489 set "Approved in round 1" on 6ba89d9; this round's end-to-end check |
| Non-marker reviews and replies don't enter the concurrency group (round-1 suggestion 1) | ✅ | "Thread replies produce skipped runs"; job `if` lines 25-28 |
| Runs serialized per PR | ✅ | job `concurrency` lines 31-33, keyed on `github.event.pull_request.number`, present in both events |
| Identical to plugins/harness/workflows/harness-review.yml on the harness branch | ✅ | "Identical to the harness copy" |

## Findings

### must-fix

None.

### suggestion

None.

### design-question

None.

## Not checked

- That a skipped job leaves a *queued* verdict run alone under real contention: the skipped runs happened while nothing else was in the group, so this rests on GitHub's documented order (job `if` before job concurrency) plus the absent runner, not on a reproduced race.
- `actionlint`: not installed.
- The ruleset accepting `github-actions[bot]`'s status as `harness/review`: ruleset settings aren't readable from here.
- Resolving the round-1 threads via GraphQL: refused from this environment, so I replied `Resolved:` without resolving them.
