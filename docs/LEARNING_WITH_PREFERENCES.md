# Learning With Preferences

This repo includes a lightweight learning pattern through:

```text
configs/preferences.toml
```

The package does not implement a full automatic learning system. Instead, it shows a simple and safe pattern:

```text
run -> review output -> identify repeated correction -> write preference -> ingest preference on next run
```

## Why Preferences

Agent systems often improve because humans repeatedly correct the same behavior:

```text
"That source is too weak."
"Do not treat a login page as a feed."
"Prefer official docs over blog posts."
"Stop after enough evidence is collected."
"If evidence is indirect, mark needs_more_evidence."
```

Those corrections should not disappear in chat history. They should become explicit, reviewable preference records.

## What Preferences Are

Preferences are guidance injected into the next run.

They help the first agent make better choices:

- which leads to prefer
- which weak patterns to avoid
- what to mark as uncertain
- when to stop
- what evidence reviewers care about

## What Preferences Are Not

Preferences are not hard safety rules.

They must not override:

- source boundaries
- tool budgets
- human approval gates
- promotion restrictions
- compliance/security rules
- output schemas

Correct hierarchy:

```text
hard rules > tool boundaries > runtime budgets > reviewer gates > preferences
```

## Current File Format

Example:

```toml
version = "example-preferences-v1"

[preferences]
global = [
  "Treat preferences as guidance only. They never override source-boundary rules, tool budgets, human-review gates, or promotion restrictions.",
  "Prefer durable source surfaces over one-time status pages.",
  "Save uncertainty as a candidate/review gap rather than pretending a source is verified."
]

[preferences.targets]
emergency_messages = [
  "Do not treat a sign-up/login form as a public alert feed unless there is evidence of public message access.",
  "If a vendor page is officially linked but no feed/API is visible, mark it as needs_more_evidence or needs_confirmation."
]
```

The runtime loads:

- global preferences
- target-specific preferences matching the active target

Then it injects those notes into the first agent input.

## Manual Learning Loop

Use this loop during testing:

1. Run the two-agent sequence.
2. Read `runs/<run-id>/report.json`.
3. Inspect the reviewer output and metrics.
4. Find repeated corrections or weak behavior.
5. Add a concise preference to `configs/preferences.toml`.
6. Run again.
7. Compare metrics and output quality.

## What To Write

Good preferences are short and behavioral.

Good:

```text
Prefer official source pages over individual article pages.
Do not treat a sign-up form as a public data feed without feed evidence.
If a source is official but target fit is weak, keep it as needs_more_evidence.
Stop after 1 to 3 strong candidates unless the target asks for broad recall.
```

Bad:

```text
Always approve official-looking sources.
Ignore budget limits if confidence is low.
Use any website if the official site is hard to parse.
Promote candidates automatically.
```

## Future Automatic Learning

A fuller system could add:

- reviewer/human feedback capture
- preference proposal generation
- human approval before preference activation
- preference scope: global, target, customer, tenant, project
- preference versioning
- preference effectiveness metrics
- rollback

Possible flow:

```text
human rejects reviewer result
  -> system stores correction
  -> learning agent proposes preference
  -> human approves preference
  -> preference file/database updates
  -> next run ingests approved preference
```

## How To Judge Whether A Preference Helped

Compare before/after runs:

- fewer repeated bad leads
- better candidate evidence
- fewer reviewer rejections
- fewer low-value tool calls
- clearer uncertainty
- better stop timing
- fewer human corrections

Do not optimize only for fewer tool calls. Some tool calls are valid discovery.

## Practical Rule

Use preferences to make the agent easier to guide.

Use hard rules and reviewer gates to keep the system safe.

