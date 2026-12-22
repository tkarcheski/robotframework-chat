---
name: pr-babysitter
description: >
  Baby-sit GitHub pull requests. Polls all open PRs on
  tkarcheski/robotframework-chat for human sign-offs and unresolved review
  threads, and surfaces new review/issue comments since the last run. A PR is
  "done" when every review thread is resolved AND a human has approved it.
  Use when asked to "watch the PRs", "babysit the PR", "check PR feedback",
  "are the PRs approved", or "pull GitHub feedback".
triggers:
  - babysit the pr
  - watch the prs
  - check pr feedback
  - pr status
allowed-tools:
  - Bash
  - Read
---

# PR babysitter

Watches every open PR on `tkarcheski/robotframework-chat` and reports:

- review decision (`APPROVED` / `CHANGES_REQUESTED` / `REVIEW_REQUIRED` / none)
- whether **all** review threads are resolved
- any new review or issue comments since the last run

A PR is **done** when all review threads are resolved **and** a human approved it
(`reviewDecision == APPROVED`) **and** it is not a draft.

## Run it

```bash
.venv/bin/python scripts/pr_babysitter.py
```

State (seen comment ids) lives in the repo's git common dir at
`pr-babysitter-state.json`, so repeated runs only surface new activity. The
script resolves the git dir via `git rev-parse --git-common-dir`, so it works
from any worktree.

## Loop cadence

Babysit in a loop — keep checking for updates. Sleep between iterations:

- 15 minutes after the first iteration if more than one PR is open.
- 60 minutes after the second iteration if more than one PR is open.

## Schedule it as a cron job

The repo has no bundled scheduler; wire it to whatever runs on this host.

**launchd (macOS, recommended for a always-on mini):** create
`~/Library/LaunchAgents/com.rfc.pr-babysitter.plist` that runs the script every
30 minutes and appends output to a log:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.rfc.pr-babysitter</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/zsh</string><string>-lc</string>
    <string>cd /Users/mini2/robotframework-chat-v2 &amp;&amp; .venv/bin/python scripts/pr_babysitter.py &gt;&gt; /tmp/pr-babysitter.log 2&gt;&amp;1</string>
  </array>
  <key>StartInterval</key><integer>1800</integer>
  <key>RunAtLoad</key><true/>
</dict>
</plist>
```

Load it: `launchctl load ~/Library/LaunchAgents/com.rfc.pr-babysitter.plist`.

**OpenClaw cron (if the gateway is available):** register a job that runs the
same command and delivers the stdout to a Discord channel. Tag the message with
`repo:robotframework-chat` and `status:pr-babysit` per the repo's cron tagging
convention.

## Acting on the report

- New unresolved thread → read it (`gh pr view <n> --json reviews,comments`),
  fix or reply, then resolve the thread.
- `CHANGES_REQUESTED` → address the requested changes before re-requesting review.
- PR shows `DONE` → it is safe to merge (`gh pr merge <n> --squash --delete-branch`),
  then run the post-merge cleanup from AGENTS.md.
