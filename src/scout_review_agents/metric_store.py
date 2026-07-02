from __future__ import annotations

from importlib import resources
from pathlib import Path
from typing import Any
import hashlib
import json
import sqlite3


class SQLiteMetricStore:
    """SQLite-backed metric store for scout/reviewer runs.

    The file-backed RunStore is the simple runtime default. This store is the
    database adaptation: it preserves raw records and writes queryable rollups
    for dashboards, reviews, and prompt/tool tuning.
    """

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)

    def write_report(self, report: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.executescript(_schema_sql())
            run_id = str(report["run_id"])
            conn.execute("DELETE FROM agent_runs WHERE id = ?", (run_id,))
            self._insert_run(conn, report)
            invocation_ids = self._insert_invocations(conn, report)
            self._insert_artifacts(conn, report)
            self._insert_tool_calls(conn, report, invocation_ids)
            self._insert_sdk_items(conn, report, invocation_ids)
            self._insert_candidates(conn, report)
            self._insert_skipped_leads(conn, report, invocation_ids)
            self._insert_metric_points(conn, report, invocation_ids)
            self._insert_events(conn, report, invocation_ids)

    def _insert_run(self, conn: sqlite3.Connection, report: dict[str, Any]) -> None:
        summary = report.get("summary") or {}
        metrics = report.get("metrics") or {}
        conn.execute(
            """
            INSERT INTO agent_runs (
              id, workflow_name, entity_name, target_key, start_url,
              allowed_domains_json, allow_linked_domain_fetches, status,
              stop_reason, summary_json, report_json, total_tool_call_count,
              total_artifact_count, total_candidate_count, total_sdk_item_count
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                report["run_id"],
                "agentic_two_agent_sequence",
                report["entity_name"],
                report["target_key"],
                report["start_url"],
                _json(report.get("allowed_domains") or []),
                1 if report.get("allow_linked_domain_fetches") else 0,
                str(summary.get("review_status") or summary.get("scout_status") or "completed"),
                str(summary.get("review_recommended_action") or ""),
                _json(summary),
                _json(report),
                int(metrics.get("tool_call_count") or 0),
                int(metrics.get("artifact_count") or 0),
                int(summary.get("candidate_count") or 0),
                int(metrics.get("sdk_item_count") or 0),
            ),
        )

    def _insert_invocations(self, conn: sqlite3.Connection, report: dict[str, Any]) -> dict[str, str]:
        invocation_ids: dict[str, str] = {}
        for phase, schema_name in (("scout", "ScoutOutput"), ("reviewer", "ReviewOutput")):
            payload = report.get(phase) if isinstance(report.get(phase), dict) else {}
            output = payload.get("output") or {}
            usage = payload.get("usage") or {}
            input_preview = str(payload.get("input_preview") or "")
            output_json = _json(output)
            invocation_id = f"{report['run_id']}:{phase}"
            invocation_ids[phase] = invocation_id
            conn.execute(
                """
                INSERT INTO agent_phase_invocations (
                  id, run_id, phase, agent_name, node_name, provider, model,
                  reasoning_effort, verbosity, structured_output_schema,
                  max_turns, prompt_cache_key, prompt_cache_retention,
                  response_include_json, status, input_sha256, input_preview,
                  output_sha256, output_preview, output_json, usage_json,
                  tool_budget_json, tool_call_count, sdk_item_count
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    invocation_id,
                    report["run_id"],
                    phase,
                    payload.get("agent_name") or f"{phase.title()} Agent",
                    phase,
                    "openai_agents_sdk",
                    report.get("model") or "",
                    report.get("reasoning_effort") or "",
                    "low",
                    schema_name,
                    int(payload.get("max_turns") or 0),
                    payload.get("prompt_cache_key"),
                    "24h",
                    _json(["reasoning.encrypted_content"]),
                    "succeeded" if output else "failed",
                    _sha256(input_preview),
                    input_preview[:12000],
                    _sha256(output_json),
                    output_json[:12000],
                    output_json,
                    _json(usage),
                    _json(payload.get("tool_budgets") or {}),
                    _phase_tool_count(report, phase),
                    len(((report.get("sdk_items") or {}).get(phase) or [])),
                ),
            )
        return invocation_ids

    def _insert_artifacts(self, conn: sqlite3.Connection, report: dict[str, Any]) -> None:
        for artifact in report.get("artifacts") or []:
            metadata = artifact.get("metadata") or {}
            conn.execute(
                """
                INSERT INTO agent_artifacts (
                  id, run_id, source_url, parent_url, artifact_type, http_status,
                  final_url, content_type, content_sha256, byte_count, truncated,
                  text_preview, metadata_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    artifact.get("artifact_id"),
                    report["run_id"],
                    artifact.get("source_url"),
                    artifact.get("parent_url"),
                    artifact.get("artifact_type"),
                    metadata.get("http_status"),
                    metadata.get("final_url"),
                    metadata.get("content_type"),
                    metadata.get("content_sha256"),
                    metadata.get("byte_count"),
                    1 if metadata.get("truncated") else 0,
                    artifact.get("text_preview") or "",
                    _json(metadata),
                    artifact.get("created_at"),
                ),
            )

    def _insert_tool_calls(self, conn: sqlite3.Connection, report: dict[str, Any], invocation_ids: dict[str, str]) -> None:
        for call in report.get("tool_calls") or []:
            phase = call.get("phase") if call.get("phase") in invocation_ids else None
            output = call.get("output") or {}
            conn.execute(
                """
                INSERT INTO agent_tool_calls (
                  run_id, invocation_id, phase, agent_name, node_name, tool_name,
                  raw_arguments_json, normalized_arguments_json, status,
                  artifact_id, input_json, output_summary_json, error_type,
                  error_message, retryable, skipped_reason, budget_state_json,
                  latency_ms
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report["run_id"],
                    invocation_ids.get(phase or ""),
                    call.get("phase"),
                    f"{str(call.get('phase') or '').title()} Agent" if call.get("phase") else None,
                    call.get("phase"),
                    call.get("tool_name"),
                    _json(call.get("input") or {}),
                    _json(call.get("input") or {}),
                    call.get("status"),
                    call.get("artifact_id"),
                    _json(call.get("input") or {}),
                    _json(output),
                    output.get("error_type"),
                    output.get("message") or output.get("reason"),
                    0,
                    output.get("reason") if call.get("status") == "skipped" else None,
                    _json(output.get("budget") or {}),
                    int(call.get("latency_ms") or 0),
                ),
            )

    def _insert_sdk_items(self, conn: sqlite3.Connection, report: dict[str, Any], invocation_ids: dict[str, str]) -> None:
        for phase, items in (report.get("sdk_items") or {}).items():
            if phase not in invocation_ids:
                continue
            for item in items or []:
                conn.execute(
                    """
                    INSERT INTO agent_sdk_items (
                      run_id, invocation_id, phase, item_index, item_type, raw_item_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        report["run_id"],
                        invocation_ids[phase],
                        phase,
                        int(item.get("item_index") or 0),
                        item.get("item_type") or "",
                        _json(item.get("raw_item")),
                    ),
                )

    def _insert_candidates(self, conn: sqlite3.Connection, report: dict[str, Any]) -> None:
        scout_output = ((report.get("scout") or {}).get("output") or {})
        assessments = ((report.get("reviewer") or {}).get("output") or {}).get("candidate_assessments") or []
        for candidate in scout_output.get("possible_candidates") or []:
            assessment = _matching_assessment(candidate, assessments)
            conn.execute(
                """
                INSERT INTO agent_candidates (
                  run_id, target_key, label, url, kind, lifecycle_status,
                  validation_status, claimed_relevance, evidence,
                  artifact_ids_json, confidence, needs_review, risk_notes_json,
                  reviewer_decision, reviewer_confidence
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report["run_id"],
                    report["target_key"],
                    candidate.get("label"),
                    candidate.get("url"),
                    candidate.get("kind"),
                    "machine_reviewed" if assessment else "candidate",
                    assessment.get("decision") if assessment else "unreviewed",
                    candidate.get("claimed_relevance") or "",
                    candidate.get("evidence") or "",
                    _json(candidate.get("artifact_ids") or []),
                    float(candidate.get("confidence") or 0),
                    1 if candidate.get("needs_review", True) else 0,
                    _json((assessment or {}).get("risk_flags") or []),
                    (assessment or {}).get("decision"),
                    (assessment or {}).get("confidence"),
                ),
            )

    def _insert_skipped_leads(self, conn: sqlite3.Connection, report: dict[str, Any], invocation_ids: dict[str, str]) -> None:
        scout_output = ((report.get("scout") or {}).get("output") or {})
        for item in scout_output.get("rejected_or_skipped") or []:
            conn.execute(
                """
                INSERT INTO agent_skipped_leads (
                  run_id, invocation_id, phase, url, source, reason_code, reason_detail
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report["run_id"],
                    invocation_ids.get("scout"),
                    "scout",
                    item.get("url"),
                    item.get("source"),
                    "scout_rejected_or_skipped",
                    item.get("reason"),
                ),
            )
        for call in report.get("tool_calls") or []:
            if call.get("status") != "skipped":
                continue
            output = call.get("output") or {}
            phase = call.get("phase") if call.get("phase") in invocation_ids else None
            conn.execute(
                """
                INSERT INTO agent_skipped_leads (
                  run_id, invocation_id, phase, url, skipped_tool, reason_code,
                  reason_detail, boundary_decision_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report["run_id"],
                    invocation_ids.get(phase or ""),
                    call.get("phase"),
                    (call.get("input") or {}).get("url") or output.get("url"),
                    call.get("tool_name"),
                    output.get("reason") or "tool_skipped",
                    output.get("detail") or output.get("message"),
                    _json(output),
                ),
            )

    def _insert_metric_points(self, conn: sqlite3.Connection, report: dict[str, Any], invocation_ids: dict[str, str]) -> None:
        metrics = report.get("metrics") or {}
        run_metrics = {
            "tool_call_count": metrics.get("tool_call_count"),
            "artifact_count": metrics.get("artifact_count"),
            "sdk_item_count": metrics.get("sdk_item_count"),
            "candidate_count": (report.get("summary") or {}).get("candidate_count"),
            "skipped_tool_call_count": _tool_status_count(report, "skipped"),
            "failed_tool_call_count": _tool_status_count(report, "failed"),
            "succeeded_tool_call_count": _tool_status_count(report, "succeeded"),
        }
        for name, value in run_metrics.items():
            _insert_metric(conn, report["run_id"], None, None, name, value, "count")
        for tool_name in sorted({str(call.get("tool_name")) for call in report.get("tool_calls") or [] if call.get("tool_name")}):
            for status in sorted({str(call.get("status")) for call in report.get("tool_calls") or [] if call.get("status")}):
                count = sum(1 for call in report.get("tool_calls") or [] if call.get("tool_name") == tool_name and call.get("status") == status)
                if count:
                    _insert_metric(conn, report["run_id"], None, None, "tool_call_count_by_tool_status", count, "count", {"tool_name": tool_name, "status": status})
        for phase in ("scout", "reviewer"):
            invocation_id = invocation_ids.get(phase)
            usage = ((report.get(phase) or {}).get("usage") or {})
            for name in ("requests", "input_tokens", "output_tokens", "reasoning_output_tokens", "cached_input_tokens", "total_tokens"):
                unit = "tokens" if "tokens" in name else "count"
                _insert_metric(conn, report["run_id"], invocation_id, phase, name, usage.get(name), unit)
            _insert_metric(conn, report["run_id"], invocation_id, phase, "tool_call_count", _phase_tool_count(report, phase), "count")
            _insert_metric(conn, report["run_id"], invocation_id, phase, "sdk_item_count", len(((report.get("sdk_items") or {}).get(phase) or [])), "count")
        for call in report.get("tool_calls") or []:
            _insert_metric(
                conn,
                report["run_id"],
                invocation_ids.get(call.get("phase") or ""),
                call.get("phase"),
                "tool_latency_ms",
                call.get("latency_ms"),
                "ms",
                {"tool_name": call.get("tool_name"), "status": call.get("status")},
            )

    def _insert_events(self, conn: sqlite3.Connection, report: dict[str, Any], invocation_ids: dict[str, str]) -> None:
        sequence = 1
        sequence = _insert_event(conn, report["run_id"], None, sequence, None, "run_started", f"{report['entity_name']} / {report['target_key']}", report)
        emitted_outputs: set[str] = set()
        for call in report.get("tool_calls") or []:
            phase = call.get("phase")
            if phase == "reviewer" and "scout" not in emitted_outputs:
                sequence = _insert_phase_output_event(conn, report, invocation_ids, sequence, "scout")
                emitted_outputs.add("scout")
            sequence = _insert_event(
                conn,
                report["run_id"],
                invocation_ids.get(phase or ""),
                sequence,
                phase,
                "tool_call",
                f"{call.get('tool_name')} {call.get('status')}",
                call,
            )
        for phase in ("scout", "reviewer"):
            if phase not in emitted_outputs:
                sequence = _insert_phase_output_event(conn, report, invocation_ids, sequence, phase)
        _insert_event(conn, report["run_id"], None, sequence, None, "run_completed", _json(report.get("summary") or {})[:500], report.get("summary") or {})


def _schema_sql() -> str:
    return resources.files("scout_review_agents").joinpath("metric_schema.sql").read_text(encoding="utf-8")


def _json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, default=str)


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8", errors="replace")).hexdigest()


def _phase_tool_count(report: dict[str, Any], phase: str) -> int:
    return sum(1 for call in report.get("tool_calls") or [] if call.get("phase") == phase)


def _tool_status_count(report: dict[str, Any], status: str) -> int:
    return sum(1 for call in report.get("tool_calls") or [] if call.get("status") == status)


def _insert_metric(
    conn: sqlite3.Connection,
    run_id: str,
    invocation_id: str | None,
    phase: str | None,
    name: str,
    value: Any,
    unit: str,
    dimensions: dict[str, Any] | None = None,
) -> None:
    if value is None:
        return
    conn.execute(
        """
        INSERT INTO agent_metric_points (
          run_id, invocation_id, phase, metric_name, metric_value, metric_unit, dimensions_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (run_id, invocation_id, phase, name, float(value), unit, _json(dimensions or {})),
    )


def _matching_assessment(candidate: dict[str, Any], assessments: list[dict[str, Any]]) -> dict[str, Any] | None:
    for assessment in assessments:
        if assessment.get("url") and candidate.get("url") and assessment.get("url") == candidate.get("url"):
            return assessment
        if assessment.get("label") == candidate.get("label"):
            return assessment
    return None


def _insert_phase_output_event(
    conn: sqlite3.Connection,
    report: dict[str, Any],
    invocation_ids: dict[str, str],
    sequence: int,
    phase: str,
) -> int:
    payload = (report.get(phase) or {}).get("output") or {}
    return _insert_event(
        conn,
        report["run_id"],
        invocation_ids.get(phase),
        sequence,
        phase,
        "phase_output",
        str(payload.get("summary") or f"{phase} completed"),
        payload,
    )


def _insert_event(
    conn: sqlite3.Connection,
    run_id: str,
    invocation_id: str | None,
    sequence: int,
    phase: str | None,
    event_type: str,
    summary: str,
    payload: Any,
) -> int:
    conn.execute(
        """
        INSERT INTO agent_run_events (
          run_id, invocation_id, sequence_number, phase, event_type, summary, payload_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (run_id, invocation_id, sequence, phase, event_type, summary[:1200], _json(payload)),
    )
    return sequence + 1
