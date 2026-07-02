# Public Source Discovery Example

This example shows how to use the package for a public-source discovery workflow.

It is intentionally generic. It can represent a county, city, agency, company, vendor, product, or internal system as long as the task starts from a known source surface such as a website, portal, documentation page, or repository.

## Goal

Find possible durable source candidates for a target, then review whether those candidates have enough evidence to move forward.

Example target:

```text
emergency_messages
```

Example entity:

```text
Example Entity
```

Example start URL:

```text
https://example.gov/
```

## Flow

```text
1. Fetch the start URL.
2. First agent inspects the starting artifact and chooses tool calls.
3. First agent returns possible candidates with evidence.
4. Runtime builds a reviewer packet from candidates, artifacts, and tool calls.
5. Second agent reviews exact evidence.
6. Runtime writes metrics, artifacts, SDK items, tool calls, and final report.
```

## Command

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
when your source boundary should allow them. External links discovered from an
official page can be returned as candidates. The tool only fetches those outside
links when their domains are explicitly allowed or when
`--allow-linked-domain-fetches` is enabled for officially linked surfaces.

## Config Files Used

```text
configs/agent_instructions/scout.md
configs/agent_instructions/reviewer.md
configs/agent_runtime_profiles.toml
configs/target_profiles.toml
configs/preferences.toml
```

## What The First Agent Gets

The first agent receives:

- entity name
- target key
- target label
- start URL
- target goal
- acceptance criteria
- examples and non-examples
- scout focus
- learned preferences
- return requirements
- hard boundaries
- working budget
- seeded artifact ID from the start URL

It does not receive a hardcoded answer.

## What The Reviewer Gets

The reviewer receives:

- the first agent's summary
- candidate packet
- candidate URLs
- evidence text
- artifact IDs as evidence labels
- tool-call summary
- target review criteria
- confirmation questions

The reviewer may inspect exact candidate/supporting URLs, but should not broaden the search by default.

## Expected Result Shape

The final report has this rough shape:

```text
report.json
  run_id
  entity_name
  target_key
  start_url
  sequence
  summary
  scout
    output
    usage
  reviewer
    output
    usage
  metrics
  tool_calls
  artifacts
  sdk_items
```

See:

```text
expected_report_shape.json
```

## How To Adapt This Example

For a new discovery target:

1. Add or edit a target in `configs/target_profiles.toml`.
2. Add relevant learned guidance in `configs/preferences.toml`.
3. Adjust role wording in `configs/agent_instructions/` only if the role itself changes.
4. Adjust budgets in `configs/agent_runtime_profiles.toml`.
5. Run one small test.
6. Inspect metrics before changing code.

Only edit Python if you need:

- new tools
- different schemas
- a different sequence
- database/queue persistence
- human approval gates
- custom retrieval or hosted web search

## How To Judge The Run

Do not judge only by tool-call count.

Useful research calls may:

- prove a URL is official or in-boundary
- inspect a promising page
- reject a misleading lead
- produce evidence for the reviewer
- expose a better next question

Read:

```text
docs/METRICS_INTERPRETATION.md
docs/AGENT_RUN_METRICS_ANALYSIS_GUIDE.md
```
