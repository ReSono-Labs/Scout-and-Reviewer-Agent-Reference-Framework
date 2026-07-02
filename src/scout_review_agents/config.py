from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import tomllib


@dataclass(frozen=True)
class AgentProfile:
    key: str
    instructions: str
    max_turns: int
    tool_budgets: dict[str, int]
    prompt: dict[str, list[str]]


@dataclass(frozen=True)
class TargetProfile:
    key: str
    label: str
    goal: str
    acceptance_criteria: list[str]
    scout_focus: list[str]
    reviewer_focus: list[str]
    confirmation_questions: list[str]
    examples: list[str]
    non_examples: list[str]

    @property
    def county_confirmation_questions(self) -> list[str]:
        """Backward-compatible alias for older extracted configs."""

        return self.confirmation_questions


class ProfileStore:
    """Loads role and target configuration from files.

    This is the intended use-case ingestion point. Tune agent roles, budgets,
    working-budget text, target definitions, examples, and reviewer criteria in
    config files rather than editing runtime Python.
    """

    def __init__(self, config_dir: Path | str) -> None:
        self.config_dir = Path(config_dir)
        self._agent_payload = _read_toml(self.config_dir / "agent_runtime_profiles.toml")
        self._target_payload = _read_toml(self.config_dir / "target_profiles.toml")
        self._preferences_payload = _read_optional_toml(self.config_dir / "preferences.toml")

    def agent(self, key: str) -> AgentProfile:
        agents = self._agent_payload.get("agents")
        if not isinstance(agents, dict) or key not in agents:
            raise KeyError(f"Unknown agent profile: {key}")
        payload = agents[key]
        if not isinstance(payload, dict):
            raise ValueError(f"Agent profile must be a table: {key}")
        instructions_file = payload.get("instructions_file")
        if not isinstance(instructions_file, str) or not instructions_file:
            raise ValueError(f"Agent profile {key} requires instructions_file")
        instructions_path = (self.config_dir / instructions_file).resolve()
        if self.config_dir.resolve() not in instructions_path.parents:
            raise ValueError(f"Agent instructions must live under {self.config_dir}")
        tool_budgets = payload.get("tool_budgets")
        if not isinstance(tool_budgets, dict):
            raise ValueError(f"Agent profile {key} requires tool_budgets")
        prompt = payload.get("prompt")
        parsed_prompt: dict[str, list[str]] = {}
        if isinstance(prompt, dict):
            for section, value in prompt.items():
                parsed_prompt[str(section)] = [str(item) for item in value] if isinstance(value, list) else []
        return AgentProfile(
            key=key,
            instructions=instructions_path.read_text(encoding="utf-8").strip(),
            max_turns=_positive_int(payload.get("max_turns"), f"agents.{key}.max_turns"),
            tool_budgets={str(k): _nonnegative_int(v, f"agents.{key}.tool_budgets.{k}") for k, v in tool_budgets.items()},
            prompt=parsed_prompt,
        )

    def target(self, key: str) -> TargetProfile:
        targets = self._target_payload.get("targets")
        if not isinstance(targets, dict):
            raise ValueError("target_profiles.toml requires a [targets] table")
        payload = targets.get(key) or targets.get("default")
        if not isinstance(payload, dict):
            raise KeyError(f"Unknown target profile and no default target exists: {key}")
        return TargetProfile(
            key=key,
            label=str(payload.get("label") or key),
            goal=str(payload.get("goal") or "Find source candidates for this target."),
            acceptance_criteria=_string_list(payload.get("acceptance_criteria")),
            scout_focus=_string_list(payload.get("scout_focus")),
            reviewer_focus=_string_list(payload.get("reviewer_focus")),
            confirmation_questions=_string_list(payload.get("confirmation_questions") or payload.get("county_confirmation_questions")),
            examples=_string_list(payload.get("examples")),
            non_examples=_string_list(payload.get("non_examples")),
        )

    def preferences(self, *, target_key: str) -> list[str]:
        """Return preference/learning notes relevant to this target.

        Preferences are deliberately plain text. They are a lightweight learning
        mechanism for repeated operator corrections such as "prefer official
        source pages over press releases" or "do not treat sign-up forms as
        public feeds." Runtime code should treat these as guidance, not as
        permission to bypass safety, source-boundary, budget, or human-review
        rules.
        """

        prefs = self._preferences_payload.get("preferences")
        if not isinstance(prefs, dict):
            return []
        notes: list[str] = []
        global_notes = prefs.get("global")
        if isinstance(global_notes, list):
            notes.extend(str(item) for item in global_notes)
        targets = prefs.get("targets")
        if isinstance(targets, dict):
            target_notes = targets.get(target_key)
            if isinstance(target_notes, list):
                notes.extend(str(item) for item in target_notes)
        return [item for item in notes if item.strip()]


def _read_toml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(path)
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _read_optional_toml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _string_list(value: Any) -> list[str]:
    return [str(item) for item in value] if isinstance(value, list) else []


def _positive_int(value: Any, label: str) -> int:
    if not isinstance(value, int) or value <= 0:
        raise ValueError(f"{label} must be a positive integer")
    return value


def _nonnegative_int(value: Any, label: str) -> int:
    if not isinstance(value, int) or value < 0:
        raise ValueError(f"{label} must be a non-negative integer")
    return value
