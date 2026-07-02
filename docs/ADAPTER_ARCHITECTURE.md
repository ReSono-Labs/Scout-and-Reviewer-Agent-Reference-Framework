# Adapter Architecture

The core runtime file is:

```text
src/scout_review_agents/runtime_adapter.py
```

This file is the adapter between a generic two-agent pattern and a concrete use case.

## Why Call It An Adapter

The agent framework has several generic pieces:

- role instructions
- target profiles
- preferences
- tools
- structured outputs
- metrics
- persistence
- orchestration

The adapter binds those pieces together for a run.

It is not the policy source of truth. It should not be where you tune target-specific behavior.

## What The Adapter Does

The adapter:

1. Loads profile files.
2. Creates a run directory.
3. Seeds the starting source/artifact.
4. Builds a compact first-agent input.
5. Registers deterministic tools.
6. Runs the first agent.
7. Builds a reviewer packet from first-agent output and tool history.
8. Runs the reviewer.
9. Captures SDK items, usage, tool calls, and artifacts.
10. Writes a full report.

## What Should Stay Out Of The Adapter

Keep these out of Python when possible:

- target wording
- examples and non-examples
- preference notes
- working-budget language
- reviewer criteria
- role instructions
- per-role tool budgets

Those belong in:

```text
configs/
```

## When To Edit The Adapter

Edit the adapter only when changing generic mechanics:

- adding a new tool
- changing the output schema
- changing the agent sequence
- adding a human gate
- adding a queue/database backend
- adding retries/checkpointing
- changing SDK/provider behavior

## How This Maps To Other Domains

The default names are scout and reviewer, but the pattern is not limited to scouting.

Examples:

```text
lead finder -> lead quality reviewer
document extractor -> extraction validator
incident triage -> escalation reviewer
product researcher -> source verifier
schema mapper -> mapping reviewer
email drafter -> compliance reviewer
```

The package foundation is:

```text
first agent produces evidence-backed candidates
second agent reviews those candidates under stricter rules
metrics explain what happened
```

