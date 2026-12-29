CREATE TABLE IF NOT EXISTS observations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  incident_id TEXT NOT NULL,
  source TEXT NOT NULL,
  source_event_id TEXT NOT NULL,
  service TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('error','latency','dependency','deploy')),
  occurred_at TIMESTAMPTZ NOT NULL,
  observed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  peer_service TEXT,
  value DOUBLE PRECISION NOT NULL DEFAULT 1 CHECK (value >= 0),
  baseline DOUBLE PRECISION NOT NULL DEFAULT 0 CHECK (baseline >= 0),
  sample_count INTEGER NOT NULL DEFAULT 1 CHECK (sample_count >= 0),
  attributes JSONB NOT NULL DEFAULT '{}',
  UNIQUE(source, source_event_id)
);
CREATE INDEX IF NOT EXISTS observations_incident_time_idx ON observations(incident_id, occurred_at);
CREATE INDEX IF NOT EXISTS observations_service_time_idx ON observations(service, occurred_at);
CREATE TABLE IF NOT EXISTS analyses (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  incident_id TEXT NOT NULL,
  window_start TIMESTAMPTZ NOT NULL,
  window_end TIMESTAMPTZ NOT NULL,
  algorithm_version TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  result JSONB NOT NULL,
  CHECK (window_end >= window_start)
);
