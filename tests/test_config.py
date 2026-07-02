from pathlib import Path

from scout_review_agents.config import ProfileStore
from scout_review_agents.runtime_adapter import RunRequest


REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = REPO_ROOT / "configs"


def test_profiles_load() -> None:
    store = ProfileStore(CONFIG_DIR)

    scout = store.agent("scout")
    reviewer = store.agent("reviewer")
    target = store.target("emergency_messages")
    prefs = store.preferences(target_key="emergency_messages")

    assert scout.max_turns > reviewer.max_turns
    assert "first agent" in scout.instructions.lower()
    assert "second agent" in reviewer.instructions.lower()
    assert target.label == "Emergency Messages Example"
    assert prefs


def test_run_request_shape() -> None:
    request = RunRequest(
        entity_name="Example Entity",
        target_key="emergency_messages",
        start_url="https://example.gov/",
        allowed_domains=("example.gov",),
        config_dir=CONFIG_DIR,
        output_dir=Path("runs"),
        model="gpt-5.5",
        reasoning_effort="medium",
    )

    assert request.target_key == "emergency_messages"
    assert request.allowed_domains == ("example.gov",)
