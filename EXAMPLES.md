# Examples

This package includes one complete example pattern:

```text
examples/public-source-discovery/
```

The example is based on a public-source discovery workflow:

```text
Agent A finds possible official source candidates.
Agent B reviews those candidates and identifies gaps, confirmation questions, or retry needs.
```

This is only one use case. The same two-agent foundation can be reused anywhere the first agent should gather candidate evidence and the second agent should review it more strictly.

## Example Index

| Example | Purpose |
| --- | --- |
| `public-source-discovery` | Discover source pages/feeds/APIs/dashboards from an official starting URL, then review the evidence. |

## What To Look At First

For a coding LLM or new developer, read these in order:

```text
README.md
docs/WHAT_TO_ADAPT.md
docs/PACKAGE_FOUNDATION.md
docs/ADAPTER_ARCHITECTURE.md
examples/public-source-discovery/README.md
docs/DATABASE_ADAPTATION.md
configs/target_profiles.toml
configs/preferences.toml
src/scout_review_agents/runtime_adapter.py
```

The core rule:

```text
Change configs first.
Change Python only when mechanics change.
```
