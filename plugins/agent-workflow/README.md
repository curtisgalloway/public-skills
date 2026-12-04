# agent-workflow

Skills for working with a coding agent over time, not one prompt at a time: think a design
through before building, keep a long session from thrashing, hand work across a context clear,
summarize what happened, turn the lessons into instructions, review a document with a
stakeholder, and write skills that survive a change of harness.

## Installing

### Claude Code

```
/plugin marketplace add curtisgalloway/public-skills
/plugin install agent-workflow@curtisg-skills
```

Add the marketplace once per machine. `curtisg-skills` is its name, set in
`.claude-plugin/marketplace.json`. Outside a session, run the same commands as `claude plugin
marketplace add ...` and `claude plugin install ...`. For a local clone, pass its path to
`marketplace add`. Update later with `/plugin marketplace update curtisg-skills`.

### Codex

```
codex plugin marketplace add curtisgalloway/public-skills
codex plugin add agent-workflow@curtisg-skills
```

Update later with `codex plugin marketplace upgrade curtisg-skills`.

### Other agents

For Antigravity and other harnesses that read skill directories, clone the repo and link each
skill you want from `plugins/agent-workflow/skills/<name>` into your skills root. The
[top-level README](../../README.md#installing) has the paths for each harness.

Skip all of this if you installed the `everything` plugin, which already includes these
skills. Installing both loads every skill twice.

## A session, start to finish

- **`design-partner`** — before anything is built: a thinking partner for design,
  architecture, and brainstorming. It explores the problem, lays out options and trade-offs,
  and pushes back, without touching code. Triggers on "let's brainstorm", "should I", "talk
  me through the tradeoffs"; drops when the user says to build.
- **`consult`** — ask another coding agent to assess a question independently, then trade
  follow-ups until both confirm a recommendation. Any of Claude Code, Codex, Antigravity
  (`agy`) and Muse can consult another, or a different model in its own CLI (Opus consulting Fable);
  the original conversation stays in charge. Ships a Python
  helper for restricted peer sessions (an OS sandbox for `agy`, which has no read-only
  mode, and for `muse`), resumable context, bounded rounds, per-task reasoning effort, cancellation, and
  local transcripts. Needs Python 3.9+, macOS or Linux, and an authenticated counterpart
  CLI; `agy` and `muse` also need bubblewrap on Linux. A counterpart billed per token runs
  only when the user names it. Ships the `consult-runner` agent, which runs a review
  or one consensus step and returns a short report; in Claude Code a plugin hook confines it
  to the helper, and a Codex agent role is included. Triggers on "consult with Codex", "consult with Fable",
  "consult with Gemini", "consult with Muse", or "work toward consensus".
- **`project-plan`** — turn a project outcome into a detailed design, then an implementation
  plan of cohesive milestones, each sized for about 75% of a fresh session's context.
  - A new or materially revised design needs approval unless waived; an unchanged
    authoritative design is reused.
  - A milestone needs testing, review, and linked evidence before it is complete, and gets
    its own `lab-notebook` chapter.
  - By default it commits at every checkpoint, stops after one milestone for user review, and
    writes a handoff for a fresh session. Unfinished work is handed off without advancing.

  Triggers on "plan this project", "turn this design into an implementation plan", or "break
  this work into milestones".
- **`orchestrate-milestones`** — run a plan's remaining milestones end to end: recover state
  (also after a crash), then one fresh subagent per milestone following `project-plan`,
  with the orchestrator verifying each report and landing it as a pull request (push, CI,
  merge, branch cleanup) before launching the next. Pushes, merges, user questions and
  launches that need the user's approval stay in the orchestrator. Ships the
  `milestone-implementer` agent, which carries the fixed half of every brief, and a hook
  that denies it `git push` and `gh`. Triggers on "act as orchestrator" or "a fresh
  subagent per milestone, PR and merge each".
- **`quota-strategy`** — during a long unattended run led by Claude or Codex: read available
  usage pools at each milestone boundary, reserve capacity for the orchestrator, and route
  implementation to a cheaper model or the other provider. Supports either provider alone;
  stale or missing usage is unknown capacity. Ships `scripts/claude_usage.py` (reads the
  endpoint behind Claude Code's `/usage`, falling back to its cache) and
  `scripts/codex_usage.py` (reads live Codex limits by pool ID, with a timestamped offline fallback),
  both stdlib-only, plus explicit model selection for implementers. `scripts/agent_usage.py`
  reports per-day, per-model totals from available Codex rollout logs with coverage limits,
  sums `agy` and Muse session logs, and
  optionally a Google Cloud project's Vertex AI token count. Triggers on "stretch my quota",
  "how many tokens did that use", or "run this overnight".
- **`claude-model-selection`** — pick Opus 5.5 or Fable 5.1 for a session, subagent, or
  scheduled run: identify the billing mode (capped subscription, a plan where Fable bills
  usage credits, or API), route by task type, and escalate after a set number of failed Opus
  attempts. Pool checks go through `quota-strategy`'s `claude_usage.py`. Carries a
  last-reviewed date and flags itself as stale when newer models ship. Triggers on "Opus or
  Fable?" or "which Claude model should I use".
- **`codex-model-selection`** — pick GPT-6.2 Sol for general coding, GPT-6.2 Astra
  for demanding work, GPT-6.1 Terra for visual tasks, or GPT-6 Luna for a cheap command runner. Separates included allowances, paid credits, and API
  billing; selects reasoning effort and speed; and escalates on failed verification. Reuses
  `quota-strategy` for pool checks and flags stale guidance. Triggers on "which Codex model",
  "Sol or Astra", or "can Luna handle this".
- **`git-delegate`** — during: hand bulky git work (history and diff questions, commit
  sequences, rebases, branch pruning) to a subagent on a cheap model. The main agent sends a
  fixed brief and gets back a report of ten lines or fewer. Commit messages, pushes and pull
  requests stay with the main agent, which runs a security review before asking the user to
  push and checks each write itself. Triggers on "delegate git" or "save tokens on git". Shares its runner mechanics
  with `run-delegate`.
- **`run-delegate`** — during: keep test, build, lint, CI and log output out of the main
  model. Inner-loop reruns use quiet flags and a capped tail. Clean builds, full suites and CI
  logs go to a read-only cheap runner that reports pass/fail, or each failure's error lines
  quoted exactly. The main agent re-runs the check itself before any commit. Includes
  Claude and Codex launch instructions and a measured comparison of fresh and reused runners.
  Triggers on edit-test-fix loops, CI triage, or "save tokens on test output".
- **`lab-notebook`** — during: an append-only, timestamped notebook with one chapter per unit
  of work (attempts, dead ends, decisions, surprises). Its index carries timestamps that show
  when it has fallen behind. A per-project process log records where the agent's process cost
  time, as input for improving its instructions and skills. `project-plan` uses one chapter
  per milestone. Triggers on "keep a lab notebook" or "take notes as you go".
- **`intern-mode`** — during: a loop-safety posture. After twelve turns without meaningful
  progress, the agent stops, files a stuck report, and waits for direction. Stays active until
  explicitly released. Use it for "stop if you get stuck" and against silent thrashing.
- **`handoff`** — across a context clear or restart. Write mode dumps a `HANDOFF.md` the next
  session can cold-start from (task, state, decisions, dead ends, next steps); resume mode
  reads it back and continues. The reasoning is in [How To Claude](../../docs/how-to-claude.md).
- **`shared-memory`** — across clients: use the memory-mcp server, one memory that claude.ai,
  Claude Code, Codex and other MCP clients all read and write. Calls `memory_context` at the
  start of a session, searches before writing, and keeps lasting preferences in
  `preferences/` so they reach every client. Triggers on any session with `memory_*` tools,
  and on "remember this" or "what do you know about me".
- **`learn`** — after: review the session transcript for lessons that would have made it go
  smoother (failed commands, wrong tool arguments, user corrections, environment surprises)
  and propose additions to the workspace or global instruction file. It also reads the
  project's `lab-notebook` process log, routes each open entry to where its fix belongs, and
  records the outcome in the log. This is the path from private auto-memory to reviewed,
  versioned instructions.
- **`teach`** — later: summarize past sessions into teaching-oriented Markdown, one file per
  session not yet summarized (keyed on the session id in existing summary frontmatter).

**`claude-session-transcript`** is not user-invocable. It is the shared reference the
transcript-reading skills load before parsing: where the live Claude Code transcript is on
disk, and how to extract real user prompts from it (filter rules, slash-command pair
collapsing, noise stripping).

`learn` and `teach` share the [session history reference](skills/learn/references/session-history.md).
On Codex they select a project and thread and read its turns. On Claude Code they use the
Claude transcript reference above.

## Reviewing a document with someone

- **`gdoc-review-loop`** — review a repo-owned Markdown document with a stakeholder through
  Google Docs, in numbered rounds.
  - The file in git stays the source of truth; each round is a new Doc built from it.
  - The reviewer's direct edits (decisions) and margin comments (instructions) are read back
    and applied, and the reply to their comments opens the next round.
  - The title identifies the round and its status. Each superseded Doc keeps its review history.

  Needs a Drive connection with document creation, body and comment reading, folder search,
  rename, and move capabilities. Ships two stdlib-only scripts: `scripts/round_text.py`
  builds the round text, and `scripts/doc_diff.py` finds direct edits under the
  Markdown-to-Doc-to-text conversion noise.

## Writing skills that outlive a harness

- **`agent-agnostic-skills`** — how to write skills, hooks, subagent definitions, and
  agent-facing scripts that survive a change of agent, and how to port one that didn't.
  Harness lock-in fails silently: a tool-name table that matches nothing allows everything.
  The skill is mostly about turning those invisible no-ops into checkable behavior. Ships
  `scripts/portability_scan.py` (a mechanical check for these assumptions), a dated
  cross-harness reference matrix under `references/`, and tests under `tests/`.

## Tests

```bash
python3 -m unittest discover -s plugins/agent-workflow/skills/agent-agnostic-skills/tests -v
python3 -m unittest discover -s plugins/agent-workflow/skills/consult/tests -v
python3 -m unittest discover -s plugins/agent-workflow/skills/handoff/tests -v
python3 -m unittest discover -s plugins/agent-workflow/skills/orchestrate-milestones/tests -v
python3 -m unittest discover -s plugins/agent-workflow/skills/quota-strategy/tests -v
```
