from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4
import hashlib
import json


@dataclass
class Artifact:
    artifact_id: str
    source_url: str | None
    parent_url: str | None
    artifact_type: str
    text_preview: str
    metadata: dict[str, Any]
    created_at: str


@dataclass
class RunStore:
    """File-backed artifact and metric store for local framework runs."""

    run_dir: Path
    artifacts: dict[str, Artifact] = field(default_factory=dict)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    sdk_items: dict[str, list[dict[str, Any]]] = field(default_factory=lambda: {"scout": [], "reviewer": []})
    current_phase: str | None = None

    @classmethod
    def create(cls, base_dir: Path | str) -> "RunStore":
        root = Path(base_dir)
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
        run_dir = root / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "artifacts").mkdir(exist_ok=True)
        return cls(run_dir=run_dir)

    def save_artifact(
        self,
        *,
        source_url: str | None,
        parent_url: str | None,
        artifact_type: str,
        text: str,
        metadata: dict[str, Any],
    ) -> Artifact:
        artifact_id = uuid4().hex
        text_preview = text[:200000]
        artifact = Artifact(
            artifact_id=artifact_id,
            source_url=source_url,
            parent_url=parent_url,
            artifact_type=artifact_type,
            text_preview=text_preview,
            metadata={
                **metadata,
                "content_sha256": hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest(),
                "byte_count": len(text.encode("utf-8", errors="replace")),
                "truncated": len(text) > len(text_preview),
            },
            created_at=_now(),
        )
        self.artifacts[artifact_id] = artifact
        (self.run_dir / "artifacts" / f"{artifact_id}.txt").write_text(text_preview, encoding="utf-8")
        self._write_json("artifacts.json", [artifact.__dict__ for artifact in self.artifacts.values()])
        return artifact

    def artifact(self, artifact_id: str) -> Artifact:
        try:
            return self.artifacts[artifact_id]
        except KeyError as exc:
            raise KeyError(f"Unknown artifact_id: {artifact_id}") from exc

    def log_tool_call(self, entry: dict[str, Any]) -> None:
        if self.current_phase and "phase" not in entry:
            entry["phase"] = self.current_phase
        self.tool_calls.append(entry)
        self._write_json("tool_calls.json", self.tool_calls)

    def set_phase(self, phase: str | None) -> None:
        self.current_phase = phase

    def log_sdk_items(self, phase: str, items: list[dict[str, Any]]) -> None:
        self.sdk_items[phase] = items
        self._write_json("sdk_items.json", self.sdk_items)

    def write_report(self, payload: dict[str, Any]) -> Path:
        path = self.run_dir / "report.json"
        path.write_text(json.dumps(payload, indent=2, sort_keys=True, default=str), encoding="utf-8")
        return path

    def _write_json(self, name: str, payload: Any) -> None:
        (self.run_dir / name).write_text(json.dumps(payload, indent=2, sort_keys=True, default=str), encoding="utf-8")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
