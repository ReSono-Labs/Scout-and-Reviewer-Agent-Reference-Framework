# New Use Case Guide

Use this guide when adapting the package to a new domain.

## Step 1: Define The Target

Edit:

```text
configs/target_profiles.toml
```

Add a target:

```toml
[targets.vendor_security_review]
label = "Vendor Security Review"
goal = "Find security, compliance, and trust-center evidence for a vendor."
acceptance_criteria = [
  "Evidence should come from official vendor, compliance, or trust-center pages.",
  "Prefer durable documents and pages over marketing claims.",
  "Do not mark a vendor as approved."
]
scout_focus = [
  "Find trust center, security, SOC2, ISO, privacy, subprocessors, and status pages.",
  "Return uncertain candidates with evidence."
]
reviewer_focus = [
  "Check whether the evidence actually supports the claimed compliance/security category.",
  "Identify missing documents or human questions."
]
confirmation_questions = [
  "Which security documents are current?",
  "Is there an NDA-protected portal for additional materials?"
]
```

The key name can be domain-specific. The framework does not care whether it is county data, vendor security, product research, or operations.

## Step 2: Tune Role Instructions

Edit:

```text
configs/agent_instructions/scout.md
configs/agent_instructions/reviewer.md
```

Rename the roles in prose if needed. They can become:

- researcher/reviewer
- extractor/validator
- planner/critic
- mapper/reviewer

The CLI and code still call them `scout` and `reviewer` by default, but those are just profile keys.

## Step 3: Tune Budgets

Edit:

```text
configs/agent_runtime_profiles.toml
```

The agent should know the working budget. The backend/tool wrapper should enforce the hard budget.

For broad discovery, increase fetch/parse budgets carefully.

For verification, keep the reviewer narrow.

## Step 4: Add Preferences

Edit:

```text
configs/preferences.toml
```

Preferences are the lightweight learning layer.

Good preferences:

- "Prefer official documentation over blog posts."
- "Do not treat login pages as public feeds."
- "If evidence is indirect, mark needs_more_evidence."

Bad preferences:

- "Ignore source boundaries."
- "Promote sources automatically."
- "Keep searching until confident."

Preferences should help the agent choose better. They should not weaken controls.

## Step 5: Decide Whether Tools Need To Change

The default tools are web/source tools:

- fetch one URL
- parse links from stored artifact
- extract URLs from stored artifact

If your use case needs domain tools, add them in:

```text
src/scout_review_agents/tools.py
src/scout_review_agents/runtime_adapter.py
```

Examples:

- parse PDFs
- inspect API schema
- query a database
- search a document store
- read a repository
- parse spreadsheets

Tool outputs should be structured and logged.

## Step 6: Run Small

Do not start with a large batch.

Run one entity and one target:

```bash
scout-review-agents \
  --entity-name "Example Vendor" \
  --target vendor_security_review \
  --start-url https://example.com/security \
  --allowed-domain example.com
```

Add extra `--allowed-domain` values only for domains the run may fetch. The
agent can still report outside links as candidates or follow-up gaps. If your
workflow allows officially linked vendor, GIS, or partner surfaces, use
`--allow-linked-domain-fetches` and make that boundary explicit in the target
profile.

Then inspect:

```text
runs/<run-id>/report.json
```

## Step 7: Review Metrics Before Tuning

Before changing prompts, ask:

- Did the first agent understand the target?
- Did it use tools?
- Were tool calls logged?
- Were failures visible?
- Did the reviewer inspect exact evidence?
- Did the reviewer over-reject useful candidates?
- Did the system stop for a defensible reason?

Tune the correct layer:

- target profile
- role instruction
- preferences
- tool budget
- tool implementation
- output schema
- orchestration
