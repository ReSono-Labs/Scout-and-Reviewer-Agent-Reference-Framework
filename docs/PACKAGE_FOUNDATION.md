# Package Foundation

This package is built around a reusable agentic control pattern:

```text
Agent A produces evidence-backed candidate work.
Agent B reviews that work under stricter criteria.
The runtime records every important action, tool call, artifact, and decision.
```

The default names are `scout` and `reviewer` because the original test case was source discovery. Those names are not the point.

The point is the separation of responsibilities:

```text
try -> collect evidence -> preserve uncertainty -> review -> decide next action
```

## Why This Matters

Many agent systems fail because one agent is asked to do too many jobs:

```text
research
classify
validate
approve
promote
explain
audit
```

This package intentionally splits the first two agentic jobs:

- The first agent explores and creates candidates.
- The second agent reviews evidence and identifies gaps.

That lets the first agent be useful without being trusted too early.

## Not Limited To Scout Use Cases

You can reuse the pattern for:

- document extraction and validation
- vendor research and review
- endpoint discovery and source validation
- lead research and quality scoring
- incident triage and escalation review
- data mapping and schema review
- email drafting and compliance review
- code investigation and findings review

## What Changes Per Use Case

Change these files:

```text
configs/target_profiles.toml
configs/preferences.toml
configs/agent_instructions/scout.md
configs/agent_instructions/reviewer.md
configs/agent_runtime_profiles.toml
```

Change Python only when the mechanics change:

- new tools
- different output schemas
- different agent sequence
- database or queue integration
- human approval gates
- hosted tools or retrieval systems

## Safe Learning Loop

The included `preferences.toml` file is the lightweight learning mechanism.

Use it for repeated operator corrections and observed preferences:

```text
"Prefer official documentation over blogs."
"Do not treat login pages as public feeds."
"If evidence is indirect, return needs_more_evidence."
```

Do not use preferences to weaken hard controls:

```text
source boundaries
tool budgets
human approval gates
promotion restrictions
```

The correct pattern is:

```text
preferences guide
rules constrain
tools log
reviewer checks
humans approve sensitive moves
```

