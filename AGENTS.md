# AGENTS.md — public-skills

## Purpose

This repository contains agent skills intended for public sharing. Skills here are general-purpose and agent-neutral, though most have been tested primarily with Google Antigravity (`agy` CLI and IDE) and Claude Code.

## Privacy rules — read before committing

This is a **public** repository. Before staging or pushing any file, verify it contains none of the following:

- Hostnames, FQDNs, or IP addresses for private machines or networks
- Internal service names or URLs (e.g. `*.internal`, `*.local`, homelab domains)
- Email addresses, usernames, or account identifiers
- Local filesystem paths that reveal a username or home directory structure (use `~` or `<path>` placeholders)
- API keys, tokens, passwords, or any credential — even expired ones
- Organization-internal terminology, project codenames, or team names
- Vault names, secret item names, or any 1Password/secrets-manager path

If a skill was originally written for a private environment and you're porting it here, **scrub it first**. Replace private values with generic placeholders and add a comment explaining what to substitute.

## Skill structure

Each skill lives in `plugins/<theme>/skills/<skill-name>/` (one theme directory per marketplace plugin, each with its own README) and must contain:

- `SKILL.md` — purpose, trigger phrases, required tools, inputs/outputs, and any caveats
- Any supporting scripts or templates the skill needs

Skills should be self-contained. If a skill needs a third-party tool, call that dependency out clearly in `SKILL.md`.

A new skill also has to be *registered* outside its own directory — the Plugins table in the root `README.md`, and the plugin's `README.md`. Check both before committing:

```bash
python3 utilities/check-skill-registration.py
```

CI runs this on every push and pull request, along with the skill test suites,
so a miss fails the build rather than going unnoticed.

## Plugin versions

Claude Code reinstalls a plugin only when the `version` in its `plugin.json`
changes, so a pull request that changes a plugin's files and leaves its version
alone never reaches anyone who installed it. Every such pull request bumps the
version, in the pull request itself:

```bash
python3 utilities/plugin-version.py bump
```

That bumps every plugin whose files changed since `origin/main`, including the
`everything` bundle when a themed plugin's skills changed. Versions are calendar
dates, `YYYY.MDD.N`: `2026.927.0` for the first release on September 27, then
`2026.927.1`. October 1 is `1001`, so versions still sort correctly across months.
Keep the version only in `plugin.json`, never in a `marketplace.json` entry.
CI runs `plugin-version.py check` and fails a pull request that skips the bump.

## Behavioral evals

Unit tests cover a skill's scripts. Whether the *skill text* makes an agent
behave differently is checked with `claude plugin eval`, which runs a case
against the plugin and against a no-plugin baseline and reports the delta.
Cases live in `plugins/<plugin>/evals/<case>/` as a `case.yaml` (prompt,
budget, graders) plus a `fixture.sh` that builds the workspace. Run from the
plugin directory:

```bash
claude plugin eval . --scaffold --trust-plugin --allow-tools Bash Write Edit \
  --judge-model sonnet --no-publish
```

Each run is a real agent session on your credential, so budget a few dollars
and several minutes per case; `--case <name>` and `--ablation none` narrow a
run while iterating. `evals/results/` is gitignored. On macOS, Apple's
`/usr/bin/git` and `/usr/bin/python3` are xcrun shims that cannot run inside
the eval sandbox; point `/usr/local/bin/git` and `/usr/local/bin/python3` at
real binaries first.

## Writing portable skills

- Use generic placeholder names (`example.com`, `<your-host>`, `<path/to/file>`) instead of real values
- Avoid hardcoding shell paths — use `command -v` or `which` guards when a tool may not be present
- Prefer POSIX-compatible shell constructs; call out macOS/Linux differences explicitly
- Do not reference internal infrastructure, private repos, or personal accounts

## License

All skills in this repository are released under the Apache 2.0 license. The
full grant lives in `LICENSE` at the repo root; source files carry only the
SPDX identifier, not the boilerplate:

```
# SPDX-FileCopyrightText: <year> contributors
# SPDX-License-Identifier: Apache-2.0
```

Use the file's own comment syntax — `#` for Python/shell, `//` for Rust, and an
HTML comment block for Markdown (placed *after* the YAML frontmatter, never
before it, or the frontmatter will not parse):

```
<!--
SPDX-FileCopyrightText: <year> contributors
SPDX-License-Identifier: Apache-2.0
-->
```
