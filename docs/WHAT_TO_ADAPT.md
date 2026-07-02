# What To Adapt

This repo is a working example of an agent workflow, not a product you should
drop into production unchanged.

It demonstrates a pattern:

```text
candidate discovery -> evidence review -> auditable metrics
```

Use it to understand how to structure an agentic workflow, then adapt the
domain-specific pieces to your own application.

## How The Workflow Runs

1. The CLI builds a `RunRequest` from the entity, target, start URL, allowed
   domains, model settings, and optional metrics database path.
2. The runtime loads file-based profiles from `configs/`.
3. The start URL is fetched and stored as an artifact.
4. The first agent receives the entity, target criteria, preferences, budgets,
   source-boundary notes, and artifact ID.
5. The first agent uses registered tools and returns candidate evidence. It is
   allowed to be uncertain.
6. The runtime builds a reviewer packet from the first agent output, artifacts,
   tool calls, skipped leads, open questions, and tool budgets.
7. The second agent reviews the exact evidence packet. It should not become a
   broad researcher.
8. The runtime writes JSON report files and, when `--metrics-db` is supplied,
   a normalized SQLite metrics database.

## Generic Core

These parts are the reusable pattern:

- two-phase scout/reviewer sequence
- first agent creates candidates, not truth
- second agent reviews evidence, gaps, and retry needs
- file-driven role instructions
- file-driven target profiles
- optional learned preferences
- structured outputs
- deterministic tool wrappers with budgets
- artifact capture
- tool-call logging
- SDK item capture
- metrics database shape
- report JSON shape

Most projects can keep this logic conceptually, even if they rewrite the
implementation inside their own stack.

## Example-Only Parts

These are included only so the repo can run as a working example:

- `emergency_messages` target
- public source discovery wording
- URL fetch/link extraction tools
- `allowed_domains` source-boundary model
- `--allow-linked-domain-fetches` behavior
- SQLite metric store
- local file-backed artifact store
- role names `scout` and `reviewer`

Replace these when your application has different tools, entities, data stores,
approval policies, or source-boundary rules.

## What You Must Change

For a real project, change these first:

| Area | Why |
| --- | --- |
| `configs/target_profiles.toml` | Defines the target, success criteria, examples, non-examples, and confirmation questions. |
| `configs/agent_instructions/scout.md` | Defines what the first agent may explore and what it must not decide. |
| `configs/agent_instructions/reviewer.md` | Defines how strict review should work and when to retry or escalate. |
| `configs/agent_runtime_profiles.toml` | Sets tool budgets, max turns, and agent-facing working budget text. |
| `configs/preferences.toml` | Stores repeated human corrections or domain preferences. |
| Source-boundary rules | Controls what the tools may fetch, inspect, or reject. |
| Tools | Replace URL/link tools with your real app tools when needed. |
| Persistence | Map JSON/SQLite records to your app database, queue, warehouse, or observability stack. |
| Human gates | Decide who can approve, reject, promote, send, publish, or retry. |
| Live eval target | Pick a small real case that proves your actual workflow, not just imports. |

## What Usually Stays The Same

The separation of responsibilities should usually stay:

```text
Controller/runtime:
- owns sequence and budgets
- builds prompts from config
- registers tools
- records metrics
- writes reports

Scout/first agent:
- explores within boundaries
- creates evidence-backed candidates
- records uncertainty
- does not approve or promote

Reviewer/second agent:
- reviews the evidence packet
- inspects exact supporting URLs/artifacts only when needed
- identifies gaps
- recommends pass/retry/human review/reject
- does not promote
```

## How To Use This Repo With An LLM

Give the repo to an LLM with a request like:

```text
Use this repo as a logic reference. Adapt the scout/reviewer pattern to my
application. Keep the candidate/review/promotion separation, tool budgets,
artifact logging, and metrics store. Replace the example target profiles,
tools, source-boundary rules, and persistence with my application's versions.
```

Then provide your domain details:

- entity type
- target/task
- allowed source boundaries
- tools the agent may call
- data the tools return
- what counts as a candidate
- what requires human approval
- database or event-store conventions
- live eval case

## Live Validation

Unit tests can check config loading, schema creation, and helper behavior. They
cannot prove an agent workflow is useful.

For an adapted project, run one small live case and inspect:

- final report summary
- scout candidates
- reviewer decisions
- tool calls
- artifacts
- skipped/rejected leads
- SDK items
- token/caching metrics
- timeline events
- database rows

The point is not to make the agent look perfect. The point is to make the run
understandable enough that you know whether to tune prompts, rules, tools,
budgets, source boundaries, or review gates.
