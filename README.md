# Agentic Scout/Review Framework

A minimal two-agent package for building evidence-first agentic workflows with
full metrics.

This repo is a working example and logic reference extracted from a current
project. The scout -> reviewer workflow works, but the package is intentionally
small and generic. Treat it as something to run, read, learn from, and adapt
rather than a drop-in production backend. Existing projects should adapt the
roles, schemas, tools, source boundaries, persistence, and review gates to their
own use case.

If you are new to the repo, start with:

```text
START_HERE.md
```

The default example is a scout/reviewer pattern:

```text
Agent 1: discover candidates and evidence
Agent 2: review that evidence with stricter criteria
```

The important part is the logic, not the words "scout" or "reviewer." This package can be adapted to other two-stage systems:

```text
researcher -> verifier
planner -> critic
extractor -> validator
mapper -> reviewer
drafting agent -> approval reviewer
triage agent -> escalation reviewer
```

The first agent is allowed to be uncertain and create candidates. The second agent is constrained to review evidence, identify gaps, and decide whether the result should move forward, retry, or require human confirmation.

## What This Package Is

This is a standalone extraction of a tested two-agent pattern:

- file-driven agent instructions
- file-driven target/use-case profiles
- optional file-driven preferences/learning notes
- deterministic tools with logging
- full tool-call, artifact, SDK-item, token, and reasoning-summary metrics
- automatic first-agent to second-agent handoff
- structured outputs for both agents

## What This Package Is Not

This is not a complete production backend. It intentionally does not include:

- auth
- admin UI
- production database models
- queue workers
- deploy scripts
- original product frontend code

Use this package as a starting framework or reference implementation.

## Why Two Agents

A common failure mode is asking one agent to do everything:

```text
search -> inspect -> classify -> validate -> approve -> promote
```

That creates confusion because the agent is acting as worker, controller, reviewer, and approver.

This package separates the first two responsibilities:

```text
candidate discovery -> evidence review
```

The first agent can try and be uncertain. The second agent reviews what the first agent collected.

The output should still be treated as candidate/review evidence, not final production truth.

## Repository Structure

```text
configs/
  agent_instructions/
    scout.md
    reviewer.md
  agent_runtime_profiles.toml
  target_profiles.toml
  preferences.toml

src/scout_review_agents/
  cli.py
  config.py
  models.py
  persistence.py
  runtime_adapter.py
  tools.py

docs/
  AGENT_RUN_METRICS_ANALYSIS_GUIDE.md
  ADAPTER_ARCHITECTURE.md
  DATABASE_ADAPTATION.md
  METRICS_INTERPRETATION.md
  NEW_USE_CASE_GUIDE.md
  WHAT_TO_ADAPT.md
```

## The Adapter File

The equivalent of the original project's `target_research.py` is:

```text
src/scout_review_agents/runtime_adapter.py
```

It is best understood as an adapter/runtime binding, not as the agent itself.

It does these jobs:

- loads file-based role profiles
- loads target/use-case profiles
- loads optional preferences
- builds compact model inputs
- registers available tools
- runs the OpenAI Agents SDK
- captures SDK items and usage
- persists tool calls and artifacts
- hands first-agent output into the reviewer
- writes a report

For a different domain, most changes should happen in `configs/`. You edit the adapter only when you need different tools, different output schemas, or a different orchestration shape.

## Quick Start

Create a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
```

Set your key:

```bash
cp .env.example .env
export OPENAI_API_KEY=your_key_here
```

Run the example:

```bash
scout-review-agents \
  --entity-name "Example Entity" \
  --target emergency_messages \
  --start-url https://example.gov/ \
  --allowed-domain example.gov \
  --metrics-db runs/metrics.sqlite \
  --output-dir runs
```

The start URL domain is allowed automatically. Add extra `--allowed-domain`
values only when the run is allowed to fetch those domains. External links can
still be reported as candidates without being fetched. If your use case permits
officially linked vendor, GIS, or partner surfaces, pass
`--allow-linked-domain-fetches`.

The run creates:

```text
runs/<run-id>/report.json
runs/<run-id>/tool_calls.json
runs/<run-id>/sdk_items.json
runs/<run-id>/artifacts.json
runs/<run-id>/artifacts/*.txt
```

The default runtime uses file-backed JSON so the example stays portable. If you
are adapting this into an existing product, also store those records in a
database so metrics can be queried across runs. This repo includes an optional
SQLite metric store:

```bash
scout-review-agents ... --metrics-db runs/metrics.sqlite
```

The store records runs, phase invocations, model usage, SDK items, tool calls,
artifacts, candidates, skipped leads, derived metric points, and timeline
events. The relational schema is included at:

```text
examples/sqlite/schema.sql
```

## What Is Generic

| Area | Generic? | What to change |
| --- | --- | --- |
| Scout/reviewer sequence | Yes | Usually keep the separation. |
| Structured outputs | Mostly | Adjust fields if your domain needs different evidence or review states. |
| Metrics/audit store | Yes | Map the schema to your app database or warehouse. |
| Target profiles | Example | Replace with your targets, criteria, examples, and confirmation questions. |
| Tools | Example | Replace URL/link tools with your app's deterministic tools. |
| Source boundaries | Example | Replace allowed-domain rules with your trust/safety policy. |
| Human gates | Pattern only | Add your approval, escalation, publish, or send process. |

Read `docs/WHAT_TO_ADAPT.md` before adapting the repo. It explains what is
reusable core logic and what is only included so the example can run.

## How To Adapt It

For most use cases:

1. Edit `configs/target_profiles.toml`.
2. Edit `configs/agent_instructions/scout.md`.
3. Edit `configs/agent_instructions/reviewer.md`.
4. Edit budgets in `configs/agent_runtime_profiles.toml`.
5. Add preference notes in `configs/preferences.toml`.
6. Run a small test.
7. Review metrics before changing prompts again.

Only edit Python when you need new tools, a new output schema, or a different orchestration pattern.

Read:

- `docs/WHAT_TO_ADAPT.md`
- `docs/NEW_USE_CASE_GUIDE.md`
- `docs/DATABASE_ADAPTATION.md`

## Learning And Preferences

`configs/preferences.toml` is the lightweight learning mechanism.

Use it for repeated human corrections:

```toml
[preferences.targets]
emergency_messages = [
  "Do not treat a sign-up/login form as a public alert feed unless there is evidence of public message access."
]
```

Preferences are injected into the first agent. They should guide behavior, not override source boundaries, budgets, human gates, or promotion rules.

## Metrics

This package logs:

- tool calls
- raw and summarized tool outputs
- artifacts
- SDK items
- model usage
- cached tokens
- reasoning summaries when exposed by the SDK
- structured final outputs
- reviewer assessments

Read:

- `docs/AGENT_RUN_METRICS_ANALYSIS_GUIDE.md`
- `docs/DATABASE_ADAPTATION.md`
- `docs/METRICS_INTERPRETATION.md`
- `docs/LEARNING_WITH_PREFERENCES.md`

See also:

- `EXAMPLES.md`
- `examples/public-source-discovery/README.md`

Important point: high tool-call count is not automatically bad. In research workflows, some calls are discovery. A call can be useful because it eliminated a bad path, proved official/source linkage, or exposed evidence needed by the reviewer.

## Safety Pattern

Recommended state levels:

```text
attempted
candidate
needs_more_evidence
needs_human_review
confirmed
promoted
```

Agents should create candidates and review recommendations. Humans or explicit downstream systems should control confirmation and promotion.
