---
name: claude-session-transcript
description: Reference doc — how to locate the live Claude Code session transcript on disk and extract real user prompts from it (filter rules, slash-command pair collapsing, noise stripping). Other skills (learn, teach) Read this file before parsing transcripts. Not a user-invocable skill.
---

<!--
SPDX-FileCopyrightText: 2026 contributors
SPDX-License-Identifier: Apache-2.0
-->

# Claude session transcript: location and extraction rules

This skill is a reference for other skills that need to read the user's prompts (or other events) from the current Claude Code session's on-disk transcript. It is not user-invocable. Other skills `Read` this file and apply its rules.

## Where transcripts live

Each session is logged as a JSONL file under the Claude configuration root:

```
$CLAUDE_ROOT/projects/<project-key>/<session-uuid>.jsonl
```

where the root is `CLAUDE_CONFIG_DIR` when it is set, and `$HOME/.claude` only by default:

```bash
CLAUDE_ROOT="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
```

Claude Code moves session history (with its other settings) when `CLAUDE_CONFIG_DIR` is set, so a lookup that hard-codes `$HOME/.claude` finds nothing for those users.

- `<project-key>` is derived from the cwd at session start: every character that is not a letter or digit (slashes, dots, underscores) replaced with a hyphen, including the leading slash. Example: `/home/alice/projects/my-project` → `-home-alice-projects-my-project`. Very long paths are shortened, so a long key may not match this rule exactly.
- `<session-uuid>` is the harness's session UUID.

Each line of the file is one JSON event — user message, assistant message, tool call, tool result, etc.

## Locating the live session

**In a hook context**, the hook's JSON stdin carries `transcript_path` (and `session_id`) — use those, whatever the configuration root. This is the authoritative mechanism: the path travels with the event, so it cannot be out of sync with the session that fired the hook.

**Otherwise**, match a session ID provided by the running harness against transcript
filenames. Confirm the recorded project and working directory. When no ID is available,
use the visible session or ask the user to choose among the project's candidates.
Modification time is useful for ordering a list, but another session may be writing
concurrently.

## Listing sessions for the current project

For skills that need to walk the project's session history (e.g. `/teach`), a shortcut that covers **one checkout**, the current directory:

```bash
CLAUDE_ROOT="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
PROJECT_KEY="$(pwd | sed 's/[^A-Za-z0-9]/-/g')"
ls -t "$CLAUDE_ROOT/projects/$PROJECT_KEY"/*.jsonl
```

`-t` sorts newest first; reverse for chronological order. This is not a full inventory of the project:

- Sessions started in another checkout of the same repository, including linked worktrees (`git worktree list`), sit under their own keys. Decide whether the task wants them: list each worktree's key on purpose, not by a looser glob that could pull in an unrelated project whose path shares a prefix.
- If the working directory changed mid-session, the live session's transcript may not be under the cwd-derived key.
- A long path's key may be shortened (see above), so a missing directory does not prove there is no history.

**Optional: the Claude Agent SDK.** If the Python SDK is already installed, its project-scoped session listing is another discovery path. Pass the project directory explicitly, and set worktree inclusion deliberately: the current SDK includes worktrees by default. Use it only to find files. Its rendered messages drop `isMeta` entries and keep compaction summaries, which differs from the rules below, so read the raw JSONL for prompt extraction.

## Extracting real user prompts

A "real user prompt" is what the user actually typed, not a synthetic event. The filter:

- `type == "user"`, AND
- `userType == "external"`, AND
- `message.content` is either:
  - a string, OR
  - an array whose first element has `type: "text"`.

Skip entries whose `message.content` is a `tool_result` array — those are tool-call results being fed back to the model, not user prompts.

### Collapse slash-command pairs

When the user types `/foo`, the transcript records two `user` entries with the same `promptId`:

1. A stub: `<command-message>foo</command-message>`
2. The expanded body that the slash command resolves to.

Treat them as **one** prompt. Keep the expanded body; record the slash-command name as metadata (e.g. `[via /foo]`) if the calling skill cares.

### Strip harness-injected noise

Inside prompt content, strip these wrapper tags and their contents — they are harness injections, not what the user typed:

- `<system-reminder>...</system-reminder>`
- `<ide_selection>...</ide_selection>`
- `<local-command-stdout>...</local-command-stdout>`
- `<local-command-stderr>...</local-command-stderr>`
- `<command-name>...</command-name>`
- `<command-message>...</command-message>`

`<command-args>...</command-args>` is the exception: drop the tags but keep the contents, which
are what the user typed after the command name.

What remains after stripping is the user's actual text.

## A jq one-liner for real user prompts

For skills that prefer jq over hand-walking the JSONL:

```bash
jq -c 'select(.type == "user" and .userType == "external")
       | select(
           (.message.content | type) == "string"
           or ((.message.content | type) == "array"
               and (.message.content[0].type == "text"))
         )' "$TRANSCRIPT"
```

This emits one JSON object per real user prompt. Slash-command pair collapsing and noise stripping are not done by the jq — apply those in the calling skill.

## Harness-injected pseudo-prompts (the `isMeta` trap)

**The filter above is necessary but NOT sufficient.** Many events have
`type == "user"` and `userType == "external"` and text content yet were injected
by the harness, not typed by the human. On a busy project they can outnumber the
real prompts 2:1 — a transcript analysis that skips this step is dominated by
machine noise (e.g. it will report a background-task completion as the user's
"most common prompt").

The harness flags injected events with **`isMeta: true`**. But `isMeta` alone
**over-captures**: it also flags genuine human prompts that were submitted
programmatically (queued "Continue …" handoffs). So combine the flag with
pattern-matching. Drop an event as noise if it is `isMeta: true` **and short**,
or if (regardless of `isMeta`) it matches one of these injected shapes:

| class | matches | what it is |
|---|---|---|
| `task_notif` | starts with `<task-notification>` (or `<hex-id> toolu_…`) | background sub-agent completion |
| `caveat` | starts with `Caveat:` / `<local-command-caveat>` | local-command output wrapper |
| `stop_hook` | starts with `Stop hook feedback` / `A session-scoped Stop hook is now active` | Stop-hook feedback |
| `goal_eval` / `goal_echo` | `^\[[^\]]+\]:\s` / a short bare `/goal` condition re-echoed | `/goal` poll-loop injections |
| `context_dump` | starts with `## Context Usage` / `**Model:**` / `**Tokens:**` | `/context` status |
| `skill_body` | starts with `Base directory for this skill:` | SKILL.md injected on skill invocation |
| `compact_summary` | starts with `This session is being continued from a previous conversation` | compaction continuation |
| `interrupted` | contains `request interrupted by user` | the user hit ESC |
| `cmd_stub` | has a `<command-name>` but no human body after tag-strip | `/clear`, `/exit`, … |

Newer builds also record an `origin` object on some injected events. In Claude Code 2.1.358 a
scheduled run's prompt has `origin.kind: "task-notification"` with
`subkind: "scheduled-trigger"`, no `isMeta`, and no wrapper text, so none of the patterns above
catch it. Check `origin` where it is present.

A genuine human prompt is then either `interactive` (not `isMeta`) or
`programmatic` (substantive but `isMeta` — keep it, tag it). **Expect to tune the
pattern list per harness version** — new injection wrappers appear over time;
re-check by grepping kept output for `toolu_`, `task-notification`, `completed
Agent`, `Base directory for this skill`.

## Reading large transcripts

Active sessions can produce JSONL files of hundreds of MB. For large files, prefer:

- `Read` with `offset`/`limit` to page through, OR
- `jq` via `Bash` to extract just the events of interest, OR
- `wc -l` first to gauge size before deciding.

Avoid `Read` without bounds on a multi-MB transcript — it will blow the agent's context.

## What this skill does NOT cover

- **Tool-call event extraction.** Pairing `tool_use` blocks in `assistant` events with their later `tool_result` events is not covered here; a calling skill that needs it defines its own rules.
- **Per-skill output formats.** What to do with the extracted prompts is each calling skill's concern.
- **Cross-session correlation.** Joining sessions that share state (e.g. a sub-agent session continuing from a parent) is not addressed here.
