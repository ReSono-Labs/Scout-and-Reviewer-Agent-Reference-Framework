from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4
import json
import os

from .config import AgentProfile, ProfileStore, TargetProfile
from .metric_store import SQLiteMetricStore
from .models import ReviewOutput, ScoutOutput
from .persistence import RunStore
from .tools import ToolBudget, extract_urls_from_artifact, fetch_url, parse_artifact_links


@dataclass(frozen=True)
class RunRequest:
    entity_name: str
    target_key: str
    start_url: str
    allowed_domains: tuple[str, ...]
    config_dir: Path
    output_dir: Path
    model: str
    reasoning_effort: str
    allow_linked_domain_fetches: bool = False
    metrics_db_path: Path | None = None


def run_two_agent_sequence(request: RunRequest) -> dict[str, Any]:
    """Run the default two-agent sequence.

    This is the framework's core adapter: load role/target profiles, build
    compact model inputs, register deterministic tools, run the first agent,
    hand its evidence packet to the second agent, and persist all metrics.

    The included roles are named "scout" and "reviewer" because that was the
    original test package. The same adapter can run other role pairs if the
    profiles, instructions, structured outputs, and tools are adjusted.
    """

    profiles = ProfileStore(request.config_dir)
    store = RunStore.create(request.output_dir)
    scout_profile = profiles.agent("scout")
    reviewer_profile = profiles.agent("reviewer")
    target_profile = profiles.target(request.target_key)
    preferences = profiles.preferences(target_key=request.target_key)

    store.set_phase("seed")
    seeded = fetch_url(
        store,
        url=request.start_url,
        allowed_domains=request.allowed_domains,
        allow_linked_domains=request.allow_linked_domain_fetches,
        reason="Seed start URL for first agent.",
    )
    scout_input = _build_scout_input(request, target_profile, scout_profile, seeded, preferences)
    store.set_phase("scout")
    scout_output, scout_usage, scout_sdk_items = _run_agent(
        phase="scout",
        profile=scout_profile,
        request=request,
        store=store,
        target_profile=target_profile,
        prompt=scout_input,
        output_type=ScoutOutput,
    )
    store.log_sdk_items("scout", scout_sdk_items)

    review_input = _build_review_input(request, target_profile, reviewer_profile, scout_output, store)
    store.set_phase("reviewer")
    review_output, review_usage, review_sdk_items = _run_agent(
        phase="reviewer",
        profile=reviewer_profile,
        request=request,
        store=store,
        target_profile=target_profile,
        prompt=review_input,
        output_type=ReviewOutput,
    )
    store.log_sdk_items("reviewer", review_sdk_items)

    report = {
        "run_id": store.run_dir.name,
        "entity_name": request.entity_name,
        "target_key": request.target_key,
        "start_url": request.start_url,
        "allowed_domains": list(request.allowed_domains),
        "allow_linked_domain_fetches": request.allow_linked_domain_fetches,
        "model": request.model,
        "reasoning_effort": request.reasoning_effort,
        "sequence": ["scout", "reviewer"],
        "summary": {
            "scout_status": scout_output.run_status,
            "scout_confidence": scout_output.confidence,
            "candidate_count": len(scout_output.possible_candidates),
            "review_status": review_output.review_status,
            "review_recommended_action": review_output.recommended_action,
            "review_confidence": review_output.confidence,
            "promotion_allowed": review_output.promotion_allowed,
        },
        "scout": {
            "agent_name": "Scout Agent",
            "input_preview": scout_input[:12000],
            "max_turns": scout_profile.max_turns,
            "tool_budgets": scout_profile.tool_budgets,
            "prompt_cache_key": _prompt_cache_key(request, "scout"),
            "output": scout_output.model_dump(mode="json"),
            "usage": scout_usage,
        },
        "reviewer": {
            "agent_name": "Reviewer Agent",
            "input_preview": review_input[:12000],
            "max_turns": reviewer_profile.max_turns,
            "tool_budgets": reviewer_profile.tool_budgets,
            "prompt_cache_key": _prompt_cache_key(request, "reviewer"),
            "output": review_output.model_dump(mode="json"),
            "usage": review_usage,
        },
        "metrics": {
            "tool_call_count": len(store.tool_calls),
            "artifact_count": len(store.artifacts),
            "sdk_item_count": len(scout_sdk_items) + len(review_sdk_items),
            "scout_sdk_item_count": len(scout_sdk_items),
            "reviewer_sdk_item_count": len(review_sdk_items),
            "run_dir": str(store.run_dir),
        },
        "tool_calls": store.tool_calls,
        "artifacts": [artifact.__dict__ for artifact in store.artifacts.values()],
        "sdk_items": store.sdk_items,
    }
    report_path = store.write_report(report)
    report["report_path"] = str(report_path)
    if request.metrics_db_path:
        SQLiteMetricStore(request.metrics_db_path).write_report(report)
    return report


def _run_agent(
    *,
    phase: str,
    profile: AgentProfile,
    request: RunRequest,
    store: RunStore,
    target_profile: TargetProfile,
    prompt: str,
    output_type: type[ScoutOutput] | type[ReviewOutput],
) -> tuple[Any, dict[str, Any], list[dict[str, Any]]]:
    from agents import Agent, ModelSettings, OpenAIProvider, RunConfig, Runner, function_tool

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is required for live runs")
    budget = ToolBudget(profile.tool_budgets)

    @function_tool
    def fetch_url_tool(url: str, parent_url: str | None = None, reason: str | None = None) -> dict[str, Any]:
        violation = budget.check("fetch_url")
        if violation:
            return {"status": "skipped", "reason": "tool_budget_exhausted", "budget": violation}
        return fetch_url(
            store,
            url=url,
            parent_url=parent_url,
            allowed_domains=request.allowed_domains,
            reason=reason,
            allow_linked_domains=request.allow_linked_domain_fetches,
        )

    @function_tool
    def parse_artifact_links_tool(artifact_id: str) -> dict[str, Any]:
        violation = budget.check("parse_artifact_links")
        if violation:
            return {"status": "skipped", "reason": "tool_budget_exhausted", "budget": violation}
        return parse_artifact_links(store, artifact_id=artifact_id)

    @function_tool
    def extract_urls_from_artifact_tool(artifact_id: str, contains: str | None = None) -> dict[str, Any]:
        violation = budget.check("extract_urls_from_artifact")
        if violation:
            return {"status": "skipped", "reason": "tool_budget_exhausted", "budget": violation}
        return extract_urls_from_artifact(store, artifact_id=artifact_id, contains=contains)

    agent = Agent(
        name=f"{phase.title()} Agent",
        instructions=profile.instructions,
        model=request.model,
        tools=[fetch_url_tool, parse_artifact_links_tool, extract_urls_from_artifact_tool],
        output_type=output_type,
    )
    run_config = RunConfig(
        model_provider=OpenAIProvider(api_key=api_key, use_responses=True),
        model_settings=ModelSettings(
            reasoning={"effort": request.reasoning_effort, "summary": "detailed"},
            verbosity="low",
            store=True,
            prompt_cache_retention="24h",
            include_usage=True,
            response_include=["reasoning.encrypted_content"],
            extra_args={"prompt_cache_key": _prompt_cache_key(request, phase)},
            metadata={
                "package": "agentic-scout-review",
                "phase": phase,
                "entity_name": request.entity_name,
                "target_key": target_profile.key,
            },
        ),
        workflow_name="agentic_two_agent_sequence",
        group_id=_prompt_cache_key(request, phase),
        trace_metadata={"phase": phase, "target_key": target_profile.key, "entity_name": request.entity_name},
    )
    result = _run_async(Runner.run(agent, prompt, max_turns=profile.max_turns, run_config=run_config))
    usage = _usage_json(getattr(result.context_wrapper, "usage", None))
    sdk_items = _sdk_items_json(result)
    final_output = getattr(result, "final_output", None)
    if isinstance(final_output, output_type):
        return final_output, usage, sdk_items
    return result.final_output_as(output_type, raise_if_incorrect_type=True), usage, sdk_items


def _build_scout_input(
    request: RunRequest,
    target: TargetProfile,
    profile: AgentProfile,
    seeded: dict[str, Any],
    preferences: list[str],
) -> str:
    lines = [
        "Two-agent framework first-phase run",
        f"Entity: {request.entity_name}",
        f"Target: {request.target_key}",
        f"Target label: {target.label}",
        f"Start URL: {request.start_url}",
        "",
        "Goal:",
        target.goal,
    ]
    _extend_list(lines, "Acceptance criteria", target.acceptance_criteria)
    _extend_list(lines, "Examples", target.examples)
    _extend_list(lines, "Non-examples", target.non_examples)
    _extend_list(lines, "First-agent focus", target.scout_focus)
    _extend_list(lines, "Learned preferences for this run", preferences)
    for section in ("return_items", "hard_boundaries", "working_budget"):
        _extend_list(lines, section.replace("_", " ").title(), profile.prompt.get(section, []))
    _extend_list(lines, "Runtime tool budget", _tool_budget_lines(profile))
    lines.extend(
        [
            f"- Linked-domain fetches: {'enabled' if request.allow_linked_domain_fetches else 'disabled'}",
            f"- Runtime hard-stops at {profile.max_turns} SDK turns.",
            "",
            "Stored artifacts available by ID:",
            f"- status: {seeded.get('status')}",
            f"- artifact_id: {seeded.get('artifact_id')}",
            f"- url: {seeded.get('url') or request.start_url}",
            "",
            "Use tools directly. Return only the structured output.",
        ]
    )
    return "\n".join(lines)


def _build_review_input(request: RunRequest, target: TargetProfile, profile: AgentProfile, scout_output: ScoutOutput, store: RunStore) -> str:
    lines = [
        "Two-agent framework second-phase review",
        f"Entity: {request.entity_name}",
        f"Target: {request.target_key}",
        f"Target label: {target.label}",
        "",
        "The first agent's job was to discover possible candidates, not validate or promote them.",
        "Your job is to review its evidence packet and inspect exact candidate/supporting URLs only when needed.",
    ]
    _extend_list(lines, "Reviewer rules", profile.prompt.get("review_rules", []))
    _extend_list(lines, "Reviewer focus", target.reviewer_focus)
    _extend_list(lines, "Acceptance criteria", target.acceptance_criteria)
    _extend_list(lines, "Suggested confirmation questions", target.confirmation_questions)
    _extend_list(lines, "Reviewer tool budget", _tool_budget_lines(profile))
    lines.extend(
        [
            f"- Linked-domain fetches: {'enabled' if request.allow_linked_domain_fetches else 'disabled'}",
            f"- Runtime hard-stops at {profile.max_turns} SDK turns.",
            "",
            "First-agent summary:",
            f"- status: {scout_output.run_status}",
            f"- confidence: {scout_output.confidence}",
            f"- summary: {scout_output.summary}",
            "",
            "Candidate packet:",
        ]
    )
    for index, candidate in enumerate(scout_output.possible_candidates, start=1):
        lines.extend(
            [
                f"{index}. {candidate.label}",
                f"   url: {candidate.url}",
                f"   kind: {candidate.kind}",
                f"   confidence: {candidate.confidence}",
                f"   claimed_relevance: {candidate.claimed_relevance}",
                f"   evidence: {candidate.evidence}",
                f"   artifact_ids: {', '.join(candidate.artifact_ids) or 'none'}",
            ]
        )
    rejected = scout_output.rejected_or_skipped
    if rejected:
        lines.extend(["", "First-agent rejected/skipped leads:"])
        for item in rejected[:8]:
            lines.append(f"- {item.url}: {item.reason}")
    _extend_list(lines, "First-agent tool observations", scout_output.tool_observations[:8])
    _extend_list(lines, "First-agent open questions", scout_output.open_questions[:8])
    lines.extend(["", "Tool-call summary:"])
    for index, call in enumerate(store.tool_calls, start=1):
        lines.append(
            "- #{n} {tool} {status}; artifact={artifact}; url={url}; output={output}".format(
                n=index,
                tool=call.get("tool_name"),
                status=call.get("status"),
                artifact=call.get("artifact_id"),
                url=(call.get("input") or {}).get("url"),
                output=_compact_json(call.get("output")),
            )
        )
    lines.extend(["", "Artifact summary:"])
    if store.artifacts:
        for artifact in list(store.artifacts.values())[:12]:
            lines.append(
                "- {artifact_id}; type={artifact_type}; status={status}; url={url}; parent={parent}".format(
                    artifact_id=artifact.artifact_id,
                    artifact_type=artifact.artifact_type,
                    status=artifact.metadata.get("http_status"),
                    url=artifact.source_url,
                    parent=artifact.parent_url,
                )
            )
    else:
        lines.append("- none")
    lines.extend(["", "Return only the structured output. Do not promote anything."])
    return "\n".join(lines)


def _extend_list(lines: list[str], title: str, values: list[str]) -> None:
    if not values:
        return
    lines.extend(["", f"{title}:"])
    lines.extend(f"- {item}" for item in values)


def _tool_budget_lines(profile: AgentProfile) -> list[str]:
    lines = []
    for name, limit in profile.tool_budgets.items():
        lines.append(f"Backend-enforced {name} budget: {limit}.")
    return lines


def _compact_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, default=str)[:700]


def _run_async(coro: Any) -> Any:
    import asyncio

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    raise RuntimeError("This runner cannot be called from an existing event loop.")


def _prompt_cache_key(request: RunRequest, phase: str) -> str:
    import hashlib

    raw = f"{request.entity_name}|{request.target_key}|{phase}|{request.model}"
    return "asr-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:48]


def _usage_json(usage: Any) -> dict[str, Any]:
    if usage is None:
        return {}
    request_entries = []
    for entry in getattr(usage, "request_usage_entries", []) or []:
        input_details = getattr(entry, "input_tokens_details", None)
        output_details = getattr(entry, "output_tokens_details", None)
        request_entries.append(
            {
                "input_tokens": getattr(entry, "input_tokens", 0),
                "output_tokens": getattr(entry, "output_tokens", 0),
                "total_tokens": getattr(entry, "total_tokens", 0),
                "cached_input_tokens": getattr(input_details, "cached_tokens", 0) if input_details else 0,
                "reasoning_output_tokens": getattr(output_details, "reasoning_tokens", 0) if output_details else 0,
            }
        )
    input_details = getattr(usage, "input_tokens_details", None)
    output_details = getattr(usage, "output_tokens_details", None)
    return {
        "requests": getattr(usage, "requests", 0),
        "input_tokens": getattr(usage, "input_tokens", 0),
        "output_tokens": getattr(usage, "output_tokens", 0),
        "total_tokens": getattr(usage, "total_tokens", 0),
        "cached_input_tokens": getattr(input_details, "cached_tokens", 0) if input_details else 0,
        "reasoning_output_tokens": getattr(output_details, "reasoning_tokens", 0) if output_details else 0,
        "request_usage_entries": request_entries,
    }


def _sdk_items_json(result: Any) -> list[dict[str, Any]]:
    items = []
    for index, item in enumerate(getattr(result, "new_items", []) or []):
        items.append(
            {
                "item_index": index,
                "item_type": type(item).__name__,
                "raw_item": _safe_json(getattr(item, "raw_item", None)),
            }
        )
    return items


def _safe_json(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, list):
        return [_safe_json(item) for item in value[:50]]
    if isinstance(value, dict):
        return {str(k): _safe_json(v) for k, v in list(value.items())[:80]}
    if hasattr(value, "model_dump"):
        try:
            return _safe_json(value.model_dump(mode="json"))
        except Exception:
            pass
    text = repr(value)
    return text[:4000]
