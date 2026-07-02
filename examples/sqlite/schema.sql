-- Metric database schema for adapting the scout/reviewer workflow.
--
-- The package runtime writes JSON files by default and can also populate these
-- tables with --metrics-db. Existing projects can map the same metric shape to
-- Postgres, SQLAlchemy, Django models, warehouse tables, or observability tools.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS agent_runs (
  id TEXT PRIMARY KEY,
  workflow_name TEXT NOT NULL DEFAULT 'agentic_two_agent_sequence',
  entity_name TEXT NOT NULL,
  target_key TEXT NOT NULL,
  start_url TEXT NOT NULL,
  allowed_domains_json TEXT NOT NULL DEFAULT '[]',
  allow_linked_domain_fetches INTEGER NOT NULL DEFAULT 0,
  ruleset_version TEXT,
  status TEXT NOT NULL DEFAULT 'started',
  stop_reason TEXT,
  summary_json TEXT NOT NULL DEFAULT '{}',
  report_json TEXT,
  total_latency_ms INTEGER,
  total_tool_call_count INTEGER NOT NULL DEFAULT 0,
  total_artifact_count INTEGER NOT NULL DEFAULT 0,
  total_candidate_count INTEGER NOT NULL DEFAULT 0,
  total_sdk_item_count INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE IF NOT EXISTS agent_phase_invocations (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  phase TEXT NOT NULL CHECK (phase IN ('scout', 'reviewer')),
  agent_name TEXT NOT NULL,
  node_name TEXT,
  provider TEXT NOT NULL DEFAULT 'openai_agents_sdk',
  model TEXT NOT NULL,
  reasoning_effort TEXT NOT NULL,
  verbosity TEXT NOT NULL DEFAULT 'low',
  structured_output_schema TEXT NOT NULL,
  max_turns INTEGER NOT NULL,
  prompt_cache_key TEXT,
  prompt_cache_retention TEXT,
  response_include_json TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL DEFAULT 'started',
  input_sha256 TEXT,
  input_preview TEXT,
  output_sha256 TEXT,
  output_preview TEXT,
  output_json TEXT,
  usage_json TEXT NOT NULL DEFAULT '{}',
  tool_budget_json TEXT NOT NULL DEFAULT '{}',
  tool_call_count INTEGER NOT NULL DEFAULT 0,
  sdk_item_count INTEGER NOT NULL DEFAULT 0,
  latency_ms INTEGER,
  error_message TEXT,
  started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  finished_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_agent_phase_invocations_run_phase
  ON agent_phase_invocations(run_id, phase);

CREATE TABLE IF NOT EXISTS agent_artifacts (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  source_url TEXT,
  parent_url TEXT,
  artifact_type TEXT NOT NULL,
  http_status INTEGER,
  final_url TEXT,
  content_type TEXT,
  content_sha256 TEXT,
  byte_count INTEGER,
  truncated INTEGER NOT NULL DEFAULT 0,
  text_preview TEXT NOT NULL,
  metadata_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_agent_artifacts_run_type
  ON agent_artifacts(run_id, artifact_type);

CREATE TABLE IF NOT EXISTS agent_tool_calls (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  invocation_id TEXT REFERENCES agent_phase_invocations(id) ON DELETE SET NULL,
  phase TEXT,
  agent_name TEXT,
  node_name TEXT,
  tool_name TEXT NOT NULL,
  raw_arguments_json TEXT NOT NULL DEFAULT '{}',
  normalized_arguments_json TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL,
  artifact_id TEXT REFERENCES agent_artifacts(id) ON DELETE SET NULL,
  input_json TEXT NOT NULL DEFAULT '{}',
  output_summary_json TEXT NOT NULL DEFAULT '{}',
  error_type TEXT,
  error_message TEXT,
  retryable INTEGER NOT NULL DEFAULT 0,
  skipped_reason TEXT,
  budget_state_json TEXT NOT NULL DEFAULT '{}',
  latency_ms INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  finished_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_agent_tool_calls_run_phase
  ON agent_tool_calls(run_id, phase);

CREATE TABLE IF NOT EXISTS agent_sdk_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  invocation_id TEXT REFERENCES agent_phase_invocations(id) ON DELETE CASCADE,
  phase TEXT NOT NULL CHECK (phase IN ('scout', 'reviewer')),
  item_index INTEGER NOT NULL,
  item_type TEXT NOT NULL,
  raw_item_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  UNIQUE (invocation_id, item_index)
);

CREATE TABLE IF NOT EXISTS agent_candidates (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  target_key TEXT NOT NULL,
  label TEXT NOT NULL,
  url TEXT,
  kind TEXT NOT NULL,
  lifecycle_status TEXT NOT NULL DEFAULT 'candidate',
  validation_status TEXT NOT NULL DEFAULT 'unreviewed',
  claimed_relevance TEXT NOT NULL,
  evidence TEXT NOT NULL,
  artifact_ids_json TEXT NOT NULL DEFAULT '[]',
  confidence REAL NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0),
  needs_review INTEGER NOT NULL DEFAULT 1,
  risk_notes_json TEXT NOT NULL DEFAULT '[]',
  reviewer_decision TEXT,
  reviewer_confidence REAL CHECK (reviewer_confidence IS NULL OR (reviewer_confidence >= 0.0 AND reviewer_confidence <= 1.0)),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_agent_candidates_run
  ON agent_candidates(run_id);

CREATE TABLE IF NOT EXISTS agent_skipped_leads (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  invocation_id TEXT REFERENCES agent_phase_invocations(id) ON DELETE SET NULL,
  phase TEXT,
  url TEXT,
  source TEXT,
  skipped_tool TEXT,
  reason_code TEXT NOT NULL,
  reason_detail TEXT,
  requires_human_gate INTEGER NOT NULL DEFAULT 0,
  boundary_decision_json TEXT NOT NULL DEFAULT '{}',
  retry_allowed INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_agent_skipped_leads_run
  ON agent_skipped_leads(run_id);

CREATE TABLE IF NOT EXISTS agent_metric_points (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  invocation_id TEXT REFERENCES agent_phase_invocations(id) ON DELETE CASCADE,
  phase TEXT,
  metric_name TEXT NOT NULL,
  metric_value REAL NOT NULL,
  metric_unit TEXT,
  dimensions_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_agent_metric_points_run_name
  ON agent_metric_points(run_id, metric_name);

CREATE TABLE IF NOT EXISTS agent_run_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  invocation_id TEXT REFERENCES agent_phase_invocations(id) ON DELETE SET NULL,
  sequence_number INTEGER NOT NULL,
  phase TEXT,
  event_type TEXT NOT NULL,
  summary TEXT NOT NULL,
  payload_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  UNIQUE (run_id, sequence_number)
);

CREATE INDEX IF NOT EXISTS idx_agent_run_events_run
  ON agent_run_events(run_id, sequence_number);
