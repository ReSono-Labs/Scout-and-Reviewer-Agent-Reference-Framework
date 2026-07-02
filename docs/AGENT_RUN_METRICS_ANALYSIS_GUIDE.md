# Agent Run Metrics And Analysis Guide

This guide explains how to instrument, review, and improve agentic systems using run metrics. It is written as a reusable framework for teams building agents, not only for this repository. The original source-discovery scout and reviewer runs are useful examples because they show a common production problem: a run may look inefficient from a raw tool-call count, while many of those calls were actually necessary discovery work.

The goal is not to make an agent look clean. The goal is to make the run understandable.

## Core Principle

An agent run should leave enough evidence for an operator or engineer to answer these questions without guessing:

- What was the agent asked to do?
- What did the agent know at the start?
- What tools could it use?
- What did it try?
- What did each tool return?
- What did it skip or reject?
- What did it decide and why?
- Where did uncertainty remain?
- Did it stop for a good reason?
- Was the output useful, even if incomplete?
- Which part should be tuned next: prompt, rules, tools, budget, loop controller, or reviewer?

If the system cannot answer those questions, prompt tuning becomes blind trial and error.

## What To Capture

### 1. Run Identity

Every run needs stable identifiers so logs can be joined later.

Capture:

- run id
- invocation id
- workflow name
- agent name
- graph node name
- tenant, customer, jurisdiction, system, or domain entity id
- target/task name
- model name
- ruleset or instruction version
- started and finished timestamps
- status
- error message, if any

Why it matters:

- Lets you compare one run against another.
- Lets you trace a bad final answer back to the exact tool and model calls.
- Lets you separate researcher runs, reviewer runs, email-draft runs, and promotion runs.

Good status values are more specific than success/failure:

- succeeded
- partial
- failed
- blocked
- needs_human_review
- no_source_found
- retry_recommended
- tool_budget_exhausted

### 2. Initial Task Contract

Store what the agent was actually asked to do, not what the developer thought it was asked to do.

Capture:

- task name
- task goal
- explicit non-goals
- target data type
- allowed output statuses
- attempt budget shown to the agent
- backend-enforced limits
- allowed tools
- disallowed tools
- source boundaries
- acceptance criteria

Why it matters:

- Many agent failures are instruction-contract failures, not model failures.
- If the target is ambiguous, the agent may block or drift.
- Example: `shelters_status` can sound like "find current open shelters." `shelter_status_source` makes clear that the goal is source discovery, not live status reporting.

### 3. Model Input Preview

Store a compact preview of the model-facing input.

Capture:

- compact plain-text prompt/input preview
- relevant artifacts or URLs given to the agent
- target-specific criteria
- budget card
- prior findings or cache summary
- any human instruction for this retry

Do not store giant rules documents in every run unless needed for audit. The backend should enforce most rules; the model should see the relevant slice.

Why it matters:

- Shows whether the agent was given the right entity, target, and source surface.
- Shows whether it was overfed irrelevant rules.
- Helps diagnose when the model was missing a required artifact id or URL.

### 4. Model Configuration

Capture:

- model
- reasoning effort
- verbosity
- structured output schema name
- max turns
- prompt cache key
- prompt cache retention
- response include fields
- store/tracing settings
- timeout settings

Why it matters:

- Regressions often come from configuration drift.
- High reasoning, low verbosity, structured output, and tool availability all affect behavior.
- Prompt caching metrics help confirm whether repeated runs are reusing cached context.

### 5. SDK Item Stream

Persist the provider or SDK item stream separately from your app-specific tool table.

Common item categories:

- reasoning item
- message output item
- tool call item
- tool call output item
- handoff item
- guardrail item

Why it matters:

- SDK-level logs are the closest thing to the actual run trajectory.
- If the SDK shows tool calls but the app database shows none, the persistence layer is broken.
- If both show no tool calls, the model probably never invoked tools.
- If the SDK shows a tool call output with an error, the tool wrapper or validation may be the issue.

Important note about thought process:

Do not depend on private hidden chain-of-thought as your operational log. Capture the auditable reasoning artifacts that the runtime exposes, such as reasoning summaries, encrypted reasoning content when supported, decision logs, tool choices, tool arguments, tool outputs, and final rationale fields. Those are the records you can review, store, compare, and safely build dashboards around.

### 6. Reasoning Summaries And Decision Logs

Capture a concise agent-side decision log when the task requires investigative behavior.

Useful fields:

- step
- action
- reason
- result
- whether the lead was kept, skipped, or rejected
- next clue

Why it matters:

- Tool traces show what happened.
- Decision logs explain why the agent chose the next action.
- A reviewer can evaluate whether the agent followed a sensible path without needing hidden chain-of-thought.

Example:

```text
Step: inspected official homepage links
Action: followed a target-relevant source page
Reason: official source surface and target-relevant wording
Result: found possible ArcGIS shelter layer linked in page source
```

### 7. Tool Calls

Every tool attempt should be logged before execution.

Capture:

- tool call id
- invocation id
- tool name
- raw arguments
- normalized arguments
- status
- latency
- artifact id created
- output summary
- error type
- error message
- retryable flag
- skipped reason
- budget state

Statuses should include:

- started
- succeeded
- failed
- skipped
- rejected
- timed_out

Why "log before execution" matters:

- If argument validation fails before insert, the tool attempt disappears.
- If a network call fails before persistence, the run looks like the agent did nothing.
- If the SDK catches a function-tool exception and returns error text to the model, the database may miss the failure unless the wrapper logs it.

### 8. Tool Output Summaries

Do not store only "success."

For HTTP fetch tools, capture:

- requested URL
- final URL
- HTTP status
- content type
- byte count
- truncated flag
- artifact id
- boundary decision

For link parsing tools, capture:

- artifact id
- base URL
- link count
- top extracted links with labels/relevance

For GIS/API tools, capture:

- normalized service URL
- service type
- layer count
- layer names
- field names
- sample record count
- validation status

For web search tools, capture:

- query
- allowed domains or source filters
- accepted results
- review-required results
- rejected results
- rejection reasons

Why it matters:

- A failed final output can still contain valuable intermediate findings.
- Reviewers need evidence, not just the agent's conclusion.
- Efficiency analysis depends on knowing which calls produced useful information.

### 9. Artifacts

Artifacts are the evidence layer.

Capture:

- artifact id
- source URL
- parent URL
- artifact type
- HTTP status
- content hash
- text preview
- metadata
- fetched timestamp

Why it matters:

- Lets a reviewer inspect what the agent actually saw.
- Lets future runs reuse prior evidence without fetching again.
- Lets the system distinguish current live data from stable source pages.

For source-discovery agents, artifacts are often more valuable than final summaries because they become the cache for later review, outreach, and ingestion work.

### 10. Candidates

Agents should create candidates, not truth.

Capture:

- candidate URL
- candidate kind
- claimed target type
- confidence
- evidence artifact ids
- evidence text
- official-boundary reason
- lifecycle status
- validation status
- risk notes
- needs review flag

Useful lifecycle statuses:

- discovered
- candidate
- machine_review_passed
- needs_human_review
- rejected
- confirmation_needed
- confirmed
- approved_for_ingestion
- promoted

Why it matters:

- Lets agents be uncertain without corrupting production.
- Prevents "found a link" from becoming "verified source."
- Creates useful input for reviewer agents and human review.

### 11. Rejections And Skips

Rejected and skipped leads are not noise. They are part of the search map.

Capture:

- skipped URL
- skipped tool
- source of the lead
- reason code
- human gate required flag
- boundary decision
- whether retry is allowed

Why it matters:

- Prevents repeated bad attempts.
- Explains why a run did not use a tempting source.
- Helps improve source-boundary rules.

Common reason codes:

- out_of_boundary
- broad_web_requires_human_gate
- social_media_or_forum
- vendor_not_officially_linked
- duplicate
- irrelevant_target
- current_status_not_source
- tool_budget_exhausted
- runtime_error
- missing_artifact_id

### 12. Budgets And Attempts

Tell the agent the working budget, but enforce the hard budget in code.

Capture:

- target attempt count
- max target attempts
- tool call count
- max tool calls
- per-tool budgets
- fetch count
- web search count
- reviewer attempts
- retries
- final stop reason

Why it matters:

- Agents behave better when they know the budget.
- Backend enforcement prevents endless loops.
- Stop reasons tell you whether a run ended because it succeeded, ran out of budget, or hit a runtime failure.

Example:

```text
Agent-facing working budget:
- 3 research attempts
- stop after 1 to 3 plausible candidates

Backend-enforced safety rail:
- max 20 SDK turns
- max 16 tool calls
- max 5 fetches
- max 1 web search
- max 1 ArcGIS inspection
```

The agent-facing budget can be lower than the backend maximum. The backend maximum is a safety rail, not a goal.

### 13. Token And Cost Metrics

Capture:

- total requests
- input tokens
- output tokens
- reasoning output tokens
- cached input tokens
- total tokens
- per-request usage entries
- prompt cache key
- cache retention

Why it matters:

- Reveals whether retries are expensive.
- Reveals whether caching is working.
- Lets you compare one prompt/rules approach against another.
- Helps determine whether a reviewer node saves money by preventing bad downstream work.

### 14. Latency Metrics

Capture:

- total invocation latency
- per-tool latency
- model request count
- fetch latency
- timeout count
- retry count

Why it matters:

- A useful agent can still be too slow for an operator workflow.
- Tool latency and model latency require different fixes.
- Latency outliers often indicate blocked network calls or oversized context.

### 15. Efficiency Metrics

Efficiency is not just "fewest tool calls."

Capture:

- useful tool calls
- low-value tool calls
- failed tool calls
- repeated tool calls
- discovery calls
- candidate-producing calls
- evidence-producing calls
- dead-end calls
- calls avoided by cache

Suggested categories:

- useful: produced evidence, candidate, contact, metadata, or a clear rejection
- discovery-useful: did not directly produce the final answer but narrowed the search
- low-value: repeated or predictable with no new information
- failed-runtime: failed because of tool/network/schema/runtime issue
- failed-judgment: failed because the agent chose a poor action
- blocked-by-policy: correctly stopped by boundary or human-gate rule

Why discovery calls are not automatically waste:

In a source-discovery run, early calls often inspect pages that do not become final candidates. That can still be correct. Those calls map the source surface, reveal which paths are irrelevant, find supporting pages, or prove a candidate is officially linked. In the original source-discovery scout example, several tool calls before the final candidate were not wasted; they were part of discovering the source path and narrowing the evidence. A reviewer should separate "did not create the final candidate" from "provided no value."

### 16. Quality Metrics

Quality metrics evaluate whether the run produced useful, safe work.

Capture:

- candidate count
- accepted candidate count
- rejected candidate count
- target fit score
- official-boundary score
- evidence strength
- confidence
- unresolved gaps
- required human checks
- false positive rate after review
- false negative rate against known gold sets
- promotion error rate

For source discovery, important metrics include:

- official-source precision
- target classification accuracy
- candidate recall
- bad-link rejection rate
- contact accuracy
- evidence completeness
- human review burden

The most important quality metric is not "did the agent find something?" It is "did the system avoid promoting wrong sources?"

### 17. Reviewer Metrics

A reviewer node should have its own metrics, separate from the researcher.

Capture:

- reviewer input candidate count
- reviewed candidate count
- accepted for human review
- needs more evidence
- rejected
- review confidence
- evidence gaps
- required human checks
- retry instruction
- confirmation questions
- reviewer tool calls
- reviewer latency and tokens

Why it matters:

- The researcher can be uncertain and exploratory.
- The reviewer should be narrower and more structured.
- Reviewer metrics tell you whether the scout found usable evidence or just interesting links.

A reviewer does not have to browse broadly. In many systems it should only inspect exact candidate/supporting URLs, stored artifacts, or evidence packets. If it needs more context, it should request a targeted retry rather than becoming another broad researcher.

### 18. Human Review Metrics

Human-in-the-loop systems need their own metrics.

Capture:

- items waiting for review
- approval rate
- rejection rate
- revision rate
- average time to decision
- common rejection reasons
- operator comments
- learned preferences
- post-approval reversals

Why it matters:

- Human review is a limited resource.
- Repeated operator corrections should become preferences or rules.
- If reviewers reject the same pattern often, tune the scout or reviewer.

### 19. Learning Records

Learning should capture corrections, not blindly mutate behavior.

Capture:

- source run id
- reviewed artifact/candidate id
- operator correction
- preference category
- before behavior
- desired behavior
- confidence
- scope
- approved by
- created timestamp

Scopes:

- global
- state
- entity
- target data type
- contact/outreach only
- reviewer only

Why it matters:

- Prevents one entity-specific correction from corrupting other entities.
- Turns repeated human feedback into controlled improvements.
- Makes future prompt/rule changes explainable.

## How To Analyze A Run

### Step 1: Confirm The Task

Ask:

- Was the target name clear?
- Was the entity/source surface provided?
- Were non-goals explicit?
- Did the agent know the attempt budget?
- Were the right tools available?

If the task was wrong, do not blame the agent first.

### Step 2: Compare SDK Items To Tool Rows

Ask:

- Did SDK `ToolCallItem` rows exist?
- Did app-level tool rows exist?
- Do counts match?
- Are failed attempts persisted?
- Are skipped attempts persisted?

Interpretation:

- SDK has tool calls, DB has none: persistence bug.
- DB has failed calls, SDK output ignores them: model/reviewer issue.
- No SDK tool calls: prompt/tool registration issue or the model chose not to use tools.
- Tool calls exist but no useful artifacts: tool or source-boundary issue.

### Step 3: Classify Tool Calls

For each call, mark:

- useful
- discovery-useful
- low-value
- failed-runtime
- failed-judgment
- blocked-by-policy

Do not call every non-final call wasted. In research loops, calls that eliminate bad paths can be useful.

### Step 4: Review The Evidence Chain

For each candidate:

- What artifact supports it?
- Was the artifact official or officially linked?
- Does the evidence actually support the target?
- Is it a source page, feed, API, GIS layer, contact page, or general info page?
- What is missing?

If the final answer has no evidence chain, the output is not reviewable.

### Step 5: Review The Stop Reason

Ask:

- Did it stop because it found enough candidates?
- Did it stop because budget was exhausted?
- Did it stop because no safe official path remained?
- Did it stop because a tool failed?
- Did it stop too early after one candidate?
- Did it keep going after enough evidence existed?

Stopping early is good when the goal is "find a plausible candidate." Continuing is good when the goal is "map all likely source types." The task contract decides which is correct.

### Step 6: Identify The Failure Layer

Most failures fall into one of these layers:

- task naming
- input missing or too broad
- prompt/rules conflict
- tool registration
- tool schema
- tool implementation
- boundary enforcement
- logging/persistence
- loop controller
- model judgment
- reviewer criteria
- human approval workflow

Fix the layer that failed. Do not add random rules to compensate for missing instrumentation.

### Step 7: Tune One Variable At A Time

Examples:

- If the model uses too many low-value fetches, tighten the agent-facing budget.
- If it stops too early, tell it the goal is "find up to N candidates, not one and done."
- If it drifts to unrelated sites, tighten source-boundary tools and reviewer criteria.
- If it misses candidate evidence, improve artifact/link extraction.
- If tool failures are invisible, fix logging before prompt tuning.

## Dashboards And Reports

A good agent-run dashboard should show:

- run summary
- task contract
- model configuration
- token usage
- latency
- SDK item timeline
- tool-call timeline
- artifacts created
- candidates created
- skipped/rejected leads
- reasoning summaries or decision log
- final structured output
- reviewer output
- human review state
- retry instruction

The timeline should make the run understandable at a glance:

```text
1. Model reasoned over stored homepage
2. Tool parsed homepage links
3. Tool fetched official shelter page
4. Tool extracted ArcGIS URLs
5. Tool inspected ArcGIS service
6. Model returned candidate_found with open questions
7. Reviewer inspected exact candidate/supporting links
8. Reviewer returned needs_confirmation
```

## Common Anti-Patterns

### Anti-Pattern: Only Logging Final Output

Final output without tool history is not debuggable.

Fix:

- persist SDK items
- persist tool calls
- persist artifacts
- persist decision logs

### Anti-Pattern: Treating Every Failed Tool Call As Wasted

A failed fetch, skipped boundary, or irrelevant page can still be useful if it prevents repeated work.

Fix:

- classify failures by reason
- separate runtime failures from discovery dead ends
- store skipped/rejected leads

### Anti-Pattern: Giant Prompt Rules

Huge rule payloads can make the agent spend effort obeying scaffolding instead of solving the task.

Fix:

- backend enforces rules
- model sees the relevant task slice
- tool schemas live in tools
- final output schema stays small

### Anti-Pattern: Agent Owns The Whole Loop

An agent should not be worker, controller, reviewer, database writer, compliance officer, and promoter at the same time.

Fix:

- graph/controller owns loop state
- tools do deterministic work
- scout finds candidates
- reviewer evaluates evidence
- human approves sensitive actions
- promoter is separate and gated

### Anti-Pattern: No Distinction Between Candidate And Verified

Finding a URL is not validation.

Fix:

- agent-writable candidate state
- reviewer-controlled review state
- human/customer-controlled promotion state

## Recommended Minimum Schema

This repo includes a SQLite-compatible example schema for these records:

```text
examples/sqlite/schema.sql
```

It also includes an optional SQLite writer. Pass `--metrics-db` during a live
run to populate the tables with raw records, rollups, metric points, and
timeline events.

For agent invocations:

```text
id
run_id
agent_name
node_name
provider
model
status
input_sha256
input_preview
output_sha256
output_preview
tool_call_count
token_usage_json
latency_ms
error_message
created_at
finished_at
```

For tool calls:

```text
id
invocation_id
run_id
agent_name
node_name
tool_name
raw_arguments_json
normalized_arguments_json
status
artifact_id
output_summary_json
error_type
error_message
latency_ms
created_at
finished_at
```

For SDK items:

```text
id
invocation_id
run_id
item_index
item_type
agent_name
raw_item_json
created_at
```

For artifacts:

```text
id
run_id
source_url
parent_url
artifact_type
http_status
content_sha256
text_preview
metadata_json
fetched_at
```

For candidates:

```text
id
run_id
target_data_type
candidate_url
candidate_kind
lifecycle_status
validation_status
confidence
evidence_artifact_ids
evidence_text
risk_notes
created_at
updated_at
```

## Practical Review Questions

Use these questions after every important run:

- Did the agent understand the task?
- Did it stay inside the allowed source boundary?
- Did it use tools directly instead of only planning?
- Did it inspect the known evidence before searching?
- Did it produce artifacts that a reviewer can inspect?
- Did it clearly separate candidates from verified truth?
- Did it stop for a defensible reason?
- Which tool calls were discovery-useful?
- Which calls were low-value?
- Were any failures hidden from the tool-call table?
- Did token usage match the value of the result?
- Did caching reduce repeated context cost?
- What should the next retry instruction be?

## Bottom Line

Agent metrics are not just cost reporting. They are the control surface for agent quality.

A useful metrics system lets the agent try, lets the system store uncertainty safely, lets reviewers see the evidence, and lets engineers improve the correct layer without guessing.

In research workflows, some tool calls will not directly produce the final answer. That does not make them wasted. Discovery involves mapping paths, rejecting weak leads, proving official boundaries, and collecting supporting evidence. The metrics system should show the difference between useful exploration and actual waste.
