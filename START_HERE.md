# Start Here

This repo is a small, reusable two-agent framework.

It is a working example and logic reference extracted from a current project.
The included workflow works, but it is meant to be learned from and adapted to a
specific product, domain, source boundary, persistence layer, and review process.
Do not treat it as a drop-in production backend.

It is built around one idea:

```text
Agent A creates evidence-backed candidate work.
Agent B reviews that work with stricter criteria.
The runtime records what happened.
```

The included default roles are called `scout` and `reviewer`, but the pattern is not limited to source discovery. You can adapt it to any workflow where one agent should produce candidate work and another should review it before anything is trusted.

## Use This When

Use this repo when you want:

- a first agent that can explore, extract, research, draft, or map candidate work
- a second agent that reviews evidence and decides whether to pass, retry, reject, or escalate
- full logs around tool calls, artifacts, model usage, SDK items, and final decisions
- a file-driven way to tune use cases without rewriting the runtime

## Read In This Order

1. `README.md`
2. `docs/WHAT_TO_ADAPT.md`
3. `examples/public-source-discovery/README.md`
4. `docs/PACKAGE_FOUNDATION.md`
5. `docs/ADAPTER_ARCHITECTURE.md`
6. `docs/DATABASE_ADAPTATION.md`
7. `docs/METRICS_INTERPRETATION.md`
8. `docs/LEARNING_WITH_PREFERENCES.md`

## What To Modify First

Most users should start with these files:

```text
configs/target_profiles.toml
configs/preferences.toml
configs/agent_instructions/scout.md
configs/agent_instructions/reviewer.md
configs/agent_runtime_profiles.toml
```

Change Python only when the mechanics change:

- new tools
- different schemas
- different agent sequence
- database or queue persistence
- human approval gates
- retrieval or hosted search integrations

## What Is Generic

Keep the pattern, replace the domain:

| Area | Usually reusable | Usually adapted |
| --- | --- | --- |
| Sequence | scout -> reviewer | role names and wording |
| Evidence model | candidates before truth | candidate fields and review states |
| Runtime | budgets, tools, handoff, metrics | tools and source boundaries |
| Persistence | run/artifact/tool/metric shape | your app database/ORM |
| Review gate | reviewer does not promote | your human approval process |

## Minimal Run

```bash
scout-review-agents \
  --entity-name "Example Entity" \
  --target emergency_messages \
  --start-url https://example.gov/ \
  --allowed-domain example.gov \
  --metrics-db runs/metrics.sqlite \
  --output-dir runs
```

The start URL domain is allowed automatically. Add extra allowed domains only
when the run is allowed to fetch them. Use `--allow-linked-domain-fetches` only
when links from an allowed parent URL may be fetched outside the explicit
domain list.

The output report is written to:

```text
runs/<run-id>/report.json
```

The example writes JSON files by default and can also persist normalized metrics
with `--metrics-db`. For existing products, start from
`examples/sqlite/schema.sql` and adapt the tables to your app's database/ORM.

## How To Judge A Run

Do not judge only by whether the run used many tool calls.

In research and evidence workflows, tool calls can be useful because they:

- discover candidates
- eliminate bad paths
- prove source boundaries
- create evidence for the reviewer
- identify missing information

Use the metrics docs to decide whether a high tool count means normal exploration, poor tool ranking, weak target criteria, or workflow drift.
