# Database Adaptation

The runtime in this repo writes JSON files by default and can also write a
normalized SQLite metrics database with:

```bash
scout-review-agents ... --metrics-db runs/metrics.sqlite
```

That keeps the example easy to run while still showing how the production
metric system should be stored.

The original project that this was extracted from wrote the same workflow shape
to database tables:

- run-level records and rollups
- scout/reviewer invocation records with prompt previews, config, usage, and latency
- fetched artifacts
- tool-call records with arguments, summaries, errors, skipped reasons, latency, and budget state
- SDK item traces
- candidate records
- skipped/rejected leads
- metric points and timeline events
- final report JSON

For a minimal relational starting point, see:

```text
examples/sqlite/schema.sql
```

The same schema is packaged for the optional SQLite metric store. In an existing
app, map the file-backed `RunStore` concepts to your own persistence layer:

```text
RunStore.run_dir        -> agent_runs
RunStore.artifacts      -> agent_artifacts
RunStore.tool_calls     -> agent_tool_calls
RunStore.sdk_items      -> agent_sdk_items
report.json             -> agent_runs.report_json
scout possible candidates -> agent_candidates
skipped/rejected leads  -> agent_skipped_leads
token/latency/count metrics -> agent_metric_points
human-readable timeline -> agent_run_events
```

The important part is not SQLite specifically. The important part is preserving
an auditable record of what the agents saw, which tools they called, what
artifacts were produced, what the scout proposed, and what the reviewer decided.

For the metrics framework, store both raw records and rollups. Raw records are
the source of truth. Rollups such as total tool calls, token usage, latency, and
candidate counts make dashboards cheap and easy to query.
