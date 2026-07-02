# Metrics Interpretation

This document explains how to interpret agent metrics and what usually needs fixing when a metric looks off.

## Key Idea

Bad metrics do not always mean a bad agent.

Sometimes the issue is:

- workflow design
- tool implementation
- prompt or rules
- target definition
- missing preferences
- insufficient evidence
- source complexity
- normal research exploration

Do not tune prompts blindly. Use metrics to locate the failing layer.

## Tool Calls

### High Tool-Call Count

Possible meanings:

- The task required real discovery.
- The starting page had many possible paths.
- The agent was mapping official/source boundaries.
- The target was underspecified.
- The tool outputs were too noisy.
- The agent was not told when to stop.
- The backend budget was too loose.

Likely layer:

- Normal research if calls produced evidence or eliminated paths.
- Prompt/rules if it kept chasing similar links.
- Workflow if there is no controller stop condition.
- Tools if outputs are too broad or poorly ranked.

### Low Tool-Call Count

Possible meanings:

- The answer was easy.
- The agent stopped early after one candidate.
- The agent did not understand it could use tools.
- Tool registration failed.
- The prompt over-constrained exploration.

Likely layer:

- Fine if candidates/evidence are strong.
- Prompt/rules if the task required broader search.
- SDK/tool registration if no tool calls occurred.

## Failed Tool Calls

Failed calls are not automatically wasted.

They may be useful if they show:

- a URL is unavailable
- access is blocked
- a candidate requires human review
- a source boundary prevents fetch
- an artifact ID is stale

Failure is bad when:

- the same failure repeats
- failures are not logged
- the agent ignores the failure
- argument validation fails before a log row is written

Likely layer:

- Tool implementation for runtime/network/parser failures.
- Prompt/schema for invalid arguments.
- Workflow for repeated failures.
- Logging for invisible failures.

## SDK Items

### SDK Tool Calls Exist But App Tool Rows Do Not

Meaning:

- Persistence or wrapper logging is broken.

Fix:

- Log tool attempts before validation/execution.
- Persist SDK item stream separately.

### No SDK Tool Calls

Meaning:

- The model did not call tools.

Possible causes:

- Prompt made tools sound optional when they were needed.
- Tools were not registered.
- The model had enough evidence in the prompt.
- The task was over-constrained.

## Token Usage

### High Input Tokens

Possible causes:

- Too much raw artifact text in prompt.
- Full rules documents injected every run.
- Reviewer receives full scout report instead of compact evidence packet.
- Repeated context is not cached.

Likely layer:

- Prompt construction.
- Context packing.
- Cache configuration.

### High Reasoning Tokens

Possible causes:

- Ambiguous target.
- Too many candidates.
- Reviewer criteria are unclear.
- Agent is asked to be worker and judge at once.

Likely layer:

- Target definition.
- Reviewer prompt.
- Workflow decomposition.

### Low Cached Tokens

Possible causes:

- Prompt cache key changes every run.
- Stable content is placed after dynamic content.
- Prompt includes timestamps or large volatile data.

Likely layer:

- Runtime adapter/cache strategy.

## Candidate Metrics

### Many Candidates

Not always bad.

Good when:

- research target expects broad recall
- candidates are clearly labeled
- reviewer narrows them later

Bad when:

- candidates lack evidence
- candidates are duplicates
- agent treats all as verified

Likely layer:

- Target criteria if too broad.
- Reviewer if not narrowing.
- Tool output if duplicate/noisy.

### Zero Candidates

Possible causes:

- No source exists.
- Source is hidden behind search/JS/auth.
- Start URL was wrong.
- Agent was too constrained.
- Tool failed.

Likely layer:

- Input/start context.
- Tooling.
- Source-boundary rules.
- Prompt if it blocked itself.

## Reviewer Metrics

### Reviewer Accepts Everything

Likely problem:

- Review criteria too weak.
- Reviewer is acting like a second researcher.
- Missing reject/needs_more_evidence examples.

Fix:

- Strengthen reviewer profile.
- Require evidence gaps and risk flags.
- Keep promotion disallowed.

### Reviewer Rejects Everything

Likely problem:

- Reviewer criteria too strict.
- Scout evidence packet is incomplete.
- Reviewer lacks tools to inspect exact evidence.

Fix:

- Allow exact-link inspection.
- Add a `needs_more_evidence` middle state.
- Improve scout evidence capture.

## Excessive Use Can Be Research

Research is not linear.

A good run may:

- inspect several pages
- reject some paths
- fetch a context page
- parse links
- inspect a candidate
- return uncertainty

Those calls are not wasted if they helped establish:

- official/source boundary
- target fit
- candidate relevance
- evidence gaps
- next confirmation questions

The metric to watch is not "fewest calls." It is:

```text
useful evidence per call
```

## Diagnosis Table

| Symptom | Likely Layer | First Fix |
| --- | --- | --- |
| No tool calls | SDK registration or prompt | Verify tools registered and prompt says to use tools when needed |
| Tool calls but no DB/log rows | Logging | Log attempts before execution |
| Many repeated fetches | Workflow/rules | Add stop condition and visited URL memory |
| High tokens | Prompt packing | Send compact evidence packet, not full raw reports |
| Reviewer makes blind decision | Workflow/tools | Give exact candidate/supporting URLs and allow exact inspection |
| Agent promotes too early | Output contract | Separate candidate, review, confirmation, promotion |
| Good candidates but high tool count | Normal research or tool ranking | Classify calls before cutting budget |
| Low confidence but useful evidence | Review process | Send to reviewer/human instead of retrying forever |

