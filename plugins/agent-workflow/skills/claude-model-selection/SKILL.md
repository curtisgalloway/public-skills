---
name: claude-model-selection
description: >-
  Choose a Claude model, effort and speed for a session, subagent, overnight
  run or API job. Check subscription limits, usage credits and API cost before
  escalating. Use for "Opus or Fable?", "which Claude model should I use?",
  "is this worth Fable?", "can Sonnet or Haiku handle this?", "should I raise
  effort?" or "should I use fast mode?"
---

<!--
SPDX-FileCopyrightText: 2026 contributors
SPDX-License-Identifier: Apache-2.0
-->

# Claude model selection

**Last reviewed** 2026-12-28

**Covers** — **[published]** [Current models][models] include Opus 5.6, Fable 5.2,
Sonnet 5.6 and Haiku 5.5. Track restricted Mythos 5.2 for freshness only ([access][choose]).

**[policy]** Start complex coding on Opus at medium effort and standard speed.
Use Sonnet for well-defined changes and Haiku for simple, checkable work at volume.
Reserve Fable for demanding reasoning where better results justify the cost. First
establish which choices the account, budget and user allow.

**Inputs** — Task, acceptance check, client and provider, billing account and seat,
available models, time and spend limits, supervision and prior failures. Give a
conditional answer if a fact is missing. No CLI is required for general advice.

**Output** — Follow the [recommendation contract](../quota-strategy/references/model-recommendation.md).
State each field or mark it unknown.

- **Model** — Exact ID on this provider. Distinguish the proposed ID from any observed fallback.
- **Effort and speed** — Give both explicitly where supported.
- **Billing mode** — Included plan, usage credits, API or provider billing, and how verified.
- **Rationale** — Cite the tagged evidence and the task constraint that decides the choice.
- **Verification** — Name the test, reference, measurement or reviewer that decides acceptance.
- **Escalate or stop** — Give both a specific trigger for changing course and a stopping condition.

**[policy]** Advice alone never authorizes launching work, switching models, changing
settings, consuming a reset or spending credits. Honor existing user instructions and
spending authorizations. Leave defaults alone.

Use exactly one tag per number or routing claim. **[published]** means Anthropic
states it in the named source. **[derived]** shows arithmetic on tagged inputs.
**[estimate]** gives a test, source and limitations. Calculations using estimates
stay estimates. **[policy]** marks recommendations, including all untagged rules.
A tag introducing a table covers its rows.

## Check freshness every time

**[policy]** Compare Covers with the [catalog][models] and the client's actual list.
Check the relevant plan, price, effort and speed sources if the decision depends on
them. A newer Opus, Fable, Sonnet, Haiku or Mythos release, a material change, or
more than 60 days since review makes this guide stale. If stale, begin with
`claude-model-selection guide is stale: <reason>` and label the recommendation
provisional. If current facts cannot be checked, say which ones are unverified.
Prefer current primary evidence. Leave revisions to the owner.

**[published]** [Claude Code][code] recommends v2.1.354 or later for Opus and
Sonnet 5.6. Fable 5.2 requires v2.1.321 or later. Aliases vary by provider and
settings. Enterprise can default to Opus 5.5, and the apps gateway's `fable`
can resolve to Fable 5. [Claude Code][code] may also change models after an access
failure or a safety flag, including for subagents.

Check version, allowlist, data retention requirements and the resolved model.
Use the provider's ID or deployment mapping. Report automatic fallback and
attribute the result to the model that actually ran.

## Establish who pays and what is eligible

**[published]** [Claude Code's `/status`][fast] shows the login method or API key row.
An [API key][signin] can override a plan login. With plan authentication,
[the Agent SDK and `claude -p`][sdk] can draw on subscription limits. With a linked
Console key, eligible Max, Ultra and Team runs can draw on [monthly API credits][monthly].
Those credits are separate from plan overage credits and exclude interactive
Claude Code. Purchased Console credit or auto-reload can take over when they run out.

Confirm the actual job's account and provider, including scheduled jobs. Never
print credentials. If unknown, name the missing fact and withhold paid or
unattended assignments.

**[published]** Standard-speed access under [plan rules][plans], the
[Opus and Sonnet release][release] and [usage credit terms][credits] follows this table.

| Billing arrangement | What applies |
|---|---|
| Max, Ultra, Team premium, legacy seat-based Enterprise premium | All Fable versions together can use up to 50% of the regular weekly allowance. Fable consumes it faster. After the cap, continuing on Fable requires usage credits. |
| Pro, Team standard, legacy seat-based Enterprise standard | Fable uses usage credits from the first token, subject to organization controls. |
| Free Claude app | Sonnet 5.6 is the default. Fable is unavailable. |
| Usage-based Enterprise or direct API | Fable is metered at API rates, subject to account terms. |

**[published]** [Pro and Max][signin] have shared five-hour and weekly limits across
Claude and Claude Code. [Verified Ultra][ultra] has weekly limits without a five-hour
window. Unverified Ultra has a temporary limit. With [usage credits][credits]
enabled, exhausting an applicable pool can trigger API-rate billing. In
[noninteractive Claude Code][code], a billable Fable request can spend credits
without prompting, including in SDK clients without a consent prompt.

**[published]** Under the [holiday offer][holiday], eligible plan usage, including
included Fable usage, counts at half weight through 2027-01-03 at 4 pm PT.
It excludes API and usage credits. The Pro and Team standard [Fable trial][offers]
ended 2026-11-16. Eligible unused Fable launch resets expire 2027-03-08 at
11:59 pm PT.

If only Fable's cap is exhausted, consider an eligible included model. A change
of model cannot restore a shared allowance. For cloud providers check the specific
contract, deployment and region. Use promotions only if visible and unexpired.
Never double the displayed balance or infer a quota multiplier from API prices,
an effort label or a short trial.

### Check capacity before assigning or escalating

**[policy]** For included usage, defer to [quota-strategy](../quota-strategy/SKILL.md)
at each work boundary, including its freshness, orchestrator reserve, implementer
and retry rules. Use the active account's `/usage` or Settings → Usage. Where
authorized, the sibling helper needs Python 3.9+ and a signed-in Claude Code.
Replace `<skill-dir>` with this skill's directory. Use the first command for
all pools or the second to check specifically for a Fable scope.

```sh
python3 "<skill-dir>/../quota-strategy/scripts/claude_usage.py" --json
python3 "<skill-dir>/../quota-strategy/scripts/claude_usage.py" --json --model fable
```

**[policy]** Interpret the [helper](../quota-strategy/scripts/claude_usage.py)
conservatively. Exit 0 means a reading, with a scope match if requested. Exit 1
means no matching scope. Exit 2 means no usable reading or invalid arguments.
A missing scope proves neither inclusion nor paid access. Check source, age,
percentages and resets for the general week, applicable short window and any
model scope. Read scoped percentages against their own bar. A missing expected
bar, undated cache, blocked helper or wrong account leaves capacity unknown.
Refresh in the UI or stop new assignments. Never work around denied access.

**[published]** [API limits][limits] depend on the organization, workspace and
model group. Requests, input tokens and output tokens have separate per-minute
limits. On a 429 respect `retry-after` when supplied.

For metered work, verify the authorized budget, balance, rate limits and stop
mechanism. For unattended work require checkpoints and an enforceable boundary
against unapproved overage, including subagents and fallbacks. If unavailable,
recommend a supervised run or wait.

## Choose an eligible route

**[published]** The [catalog][models] supplies the direct API IDs below.

**[policy]** Choose among eligible models only. Use standard speed unless the
user authorizes a latency premium. For scheduled work prefer Sonnet for bounded
units and Opus for orchestration. Keep Fable out of unattended runs unless its
role, budget and stop conditions are explicitly authorized.

| Task | Model | Effort | Acceptance check |
|---|---|---|---|
| Classification, extraction, repetitive triage | `claude-haiku-5-5` | medium, test low for volume | Schema plus labeled examples, including negatives |
| Bounded implementation, routine subagent or repeated report | `claude-sonnet-5-6` | medium | Targeted tests and diff, or reconcile with source records |
| Cross-module debugging, orchestration, long coding runs, unclear scope | `claude-opus-5-6` | medium | Reproducer, regression suite and review of changed behavior |
| Difficult reasoning still failing on Opus, or demonstrated advantage on similar work | `claude-fable-5-2` | high | Independent counterexample search, reference or expert review |

**[published]** Anthropic's [selection guide][choose] favors Opus for complex
coding, Sonnet for bounded changes and Haiku for volume. It suggests Fable if
higher-effort Opus evaluations fall short. In [Anthropic's FrontierCode 2.0 Main
comparison][release] at xhigh, Opus scored 57.6% and Fable 50.2%.

**[estimate]** [Proje Defteri][bugs] ran a small JavaScript debugging task at
medium effort 3 times per model. Opus and Fable each fixed all 18 bugs every time.
Estimated mean API cost was $0.46 for Opus and $0.91 for Fable. Opus helped build the fixture.

**[estimate]** [AppMorphy][todo] ran a date-handling change twice per model at
medium on a small Node app. Both passed 15 hidden checks. Opus averaged $0.39
and Fable $0.84 at estimated API rates. Neither study measures subscription
usage or predicts a long project.

### Escalate on evidence

- Write down what would falsify the answer. For a race, ask for a failing
  interleaving and test it. For a one-shot document, check claims against source
  material and arrange review. Missing verification alone never selects Fable.
- Fix missing inputs, broken tools, truncated output or an ambiguous check first.
  For genuine capability failures move bounded work from Haiku to Sonnet or
  Sonnet to Opus when eligible. Respect the sibling's rerun restrictions.
- **[policy]** On a reproducible reasoning miss, give Opus one focused retry at
  `xhigh` with the failing evidence if budget allows. If that already failed,
  consider one bounded Fable `high` attempt. Skip directly to Fable only with
  evidence from comparable work or an explicit user preference. Recheck the
  pools and spending authority before switching. No mandatory `max` attempt.
- If Fable is ineligible, narrow the problem or checkpoint. If its answer still
  fails, stop and report the unresolved check. Stop on acceptance, an exhausted
  budget, an unsafe overage or a content/safety refusal. A refusal stops the unit across all
  models and providers. Record any actual switch, reason, payer and outcome in an existing log.

## Set effort independently of speed

**[published]** All covered models support `low`, `medium`, `high`, `xhigh` and
`max`. [Claude Code][code] defaults all of them to `medium` absent overrides.
The [Messages API][effort] defaults Fable to `high` and the others to `medium`.
[Fable 5.2 in Claude apps][fable] defaults to `medium`. Check the [app picker][app]
for the current per-model Default and selected setting.

**[published]** In [Claude Code][code], use `--model` and `--effort` for an
explicit launch. A different-model subagent needs its own `effort` to pin the
level. In the [API][effort] use `output_config.effort`. Thinking counts against
`max_tokens`. Current Opus, Sonnet and Fable require adaptive thinking and
[reject manual `budget_tokens` or disabling thinking][app].

Use `high` for deeper work where useful. Reserve `max` for measured gains.
Allow room for the answer and bound total spend separately. Inspect the effective
settings after any switch or fallback.

**[published]** [Fast mode][speed] increases output throughput by up to 2.5×.
It does not accelerate the first token. [Claude Code fast mode][fast] uses
subscription usage credits even with plan capacity left. Console pays per token.
Switching speed can rewrite cached context. [Fast list prices][prices] below
are USD per million input / output tokens.

| Surface | Fast mode |
|---|---|
| Native Anthropic API and subscription Claude Code | Fable 5.2 $16 / $80, Opus 5.5 $8 / $40, Opus 5 preview $10 / $50. Opus 5.6 fast is not generally available here. |
| Google Cloud | Opus 5.6 and Fable 5.2 supported subject to client and region. Anthropic-managed Opus 5.6 is $8 / $40. Google sets Google-managed rates. |
| Claude Code on Bedrock, Claude Platform on AWS or Foundry | No `/fast`. Direct Foundry API fast deployments have separate IDs. |

**[published]** With [fast mode enabled][fast], a new native Claude Code
session using the Opus alias can start on Opus 5.5. Explicit Opus 5.6 can run
at standard speed even while `/fast` shows ON.

Check provider support, tier, organization permissions, actual model and speed.
For live debugging consider fast only if generation dominates elapsed time.
Never silently downgrade to get speed. Keep standard speed for unattended runs.

## Compare cost per accepted result

**[published]** [Anthropic standard global API pricing][prices] in USD per million
tokens. Each Haiku request counts cache reads and writes toward its prompt length.
The applicable band prices the whole request.

| Model | Fresh input | Output | 5 min write | 1 h write | Cache read |
|---|---:|---:|---:|---:|---:|
| Opus 5.6 | $4 | $20 | $5 | $8 | $0.20 |
| Fable 5.2 | $8 | $40 | $10 | $16 | $0.20 |
| Sonnet 5.6 | $2 | $10 | $2.50 | $4 | $0.10 |
| Haiku 5.5 ≤100,000 prompt tokens | $0.10 | $0.50 | $0.125 | $0.20 | $0.01 |
| Haiku 5.5 >100,000 prompt tokens | $0.50 | $2.50 | $0.625 | $1 | $0.05 |

**[derived]** Fable costs 2× Opus for equal fresh input ($8 ÷ $4), output
($40 ÷ $20) and writes ($10 ÷ $5 or $16 ÷ $8). Reads cost the same
($0.20 each). Two identical uncached Opus attempts equal one Fable attempt
at those matched token counts and rates, excluding other charges.

**[policy]** For a cache-heavy comparison assume 1 million cached input tokens,
100,000 fresh input tokens and 10,000 output tokens per model. Exclude cache
creation and other charges.

**[derived]** Opus costs $0.20 + 0.1 × $4 + 0.01 × $20 = $0.80.
Fable costs $0.20 + 0.1 × $8 + 0.01 × $40 = $1.40. The ratio is
$1.40 ÷ $0.80 = 1.75×. Use actual token counts for a real decision.

**[published]** [Message Batches][prices] halve base input and output prices
for these models and cannot use fast mode. US-only inference adds 10% to token rates.

For each attempted run, multiply each non-overlapping token count in millions
by its applicable rate, then add tool and provider charges. Include retries,
verification and subagents. Divide total cost by accepted results. If none pass,
report spend and failure. Compare elapsed time too. Match prompt, tools, fixture,
effort, cache state and acceptance test before comparing models. For included
plans track observed pool changes separately and flag concurrent usage.

## Owner review

**[policy]** Recheck launch facts immediately. After at least one week, compare
2–3 independent tests on current versions. Recheck effort defaults, safeguards,
pricing, plan changes, temporary offers and provider speed support. Recompute
derived values and retire unsupported estimates. Check the sibling contract and
quota rules. Update Covers, Last reviewed, route examples and sources together.
Avoid installing a duplicate synced copy under another namespace.

## Sources

- [Catalog][models], [selection guide][choose], [Opus and Sonnet release][release], [Fable release][fable]
- [Claude Code controls][code], [API effort][effort], [app settings][app], [Claude Code speed][fast], [API speed][speed]
- [Pricing][prices], [API limits][limits], [plan login][signin], [SDK billing][sdk], [monthly API credits][monthly]
- [Fable by seat][plans], [Ultra][ultra], [usage credits][credits], [holiday terms][holiday], [launch resets][offers]
- Independent tests by [Proje Defteri][bugs] and [AppMorphy][todo]

[models]: https://platform.claude.com/docs/en/models/overview
[choose]: https://platform.claude.com/docs/en/about-claude/models/choosing-a-model
[release]: https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6
[fable]: https://www.anthropic.com/claude-fable-and-mythos-5-2
[code]: https://code.claude.com/docs/en/model-config
[signin]: https://support.claude.com/en/articles/11145838-use-claude-code-with-your-pro-max-or-ultra-plan
[sdk]: https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan
[monthly]: https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans
[plans]: https://support.claude.com/en/articles/15424964-claude-fable-models-on-your-plan
[ultra]: https://support.claude.com/en/articles/17728952-what-is-the-ultra-plan
[credits]: https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans
[holiday]: https://support.claude.com/en/articles/19096155-holiday-2026-usage-promotion
[offers]: https://support.claude.com/en/articles/17506494-claude-fable-5-2-launch-offers
[limits]: https://platform.claude.com/docs/en/api/rate-limits
[effort]: https://platform.claude.com/docs/en/build-with-claude/effort
[app]: https://support.claude.com/en/articles/8664678-change-the-model-effort-and-thinking-settings
[fast]: https://code.claude.com/docs/en/fast-mode
[speed]: https://platform.claude.com/docs/en/build-with-claude/fast-mode
[prices]: https://platform.claude.com/docs/en/about-claude/pricing
[bugs]: https://projedefteri.com/en/blog/claude-opus-5-6-vs-fable-5-2/
[todo]: https://www.appmorphy.com/blog/opus-5-6-vs-opus-5-5-fable-5-2
