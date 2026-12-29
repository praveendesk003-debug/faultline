# Faultline

**Causal reconstruction for distributed incidents, with evidence attached to every hypothesis.**

> Faultline turns partial telemetry into a ranked, replayable explanation of what likely failed first, what propagated, and how confident the system is.

[![CI](https://github.com/OWNER/faultline/actions/workflows/ci.yml/badge.svg)](https://github.com/OWNER/faultline/actions/workflows/ci.yml)

![Faultline investigation view placeholder](docs/assets/investigation-placeholder.svg)

## Why this is novel

Most incident products correlate alerts with time windows and dashboards. Faultline builds a **temporal evidence graph** from service dependencies, spans, errors, retries, and deploy markers. It then ranks candidate initiating faults using a transparent score that combines temporal precedence, dependency reachability, symptom coverage, and evidence reliability. Every score links back to observations; missing telemetry lowers confidence instead of silently becoming “no fault.”

## The problem

On-call engineers in microservice systems often see a burst of downstream errors, retries, and latency alerts after a single upstream fault. Existing traces show individual requests and alert systems show symptoms, but neither reliably answers “which fault initiated this cascade?” when clocks drift, sampling drops spans, retries multiply events, or independent faults overlap. Faultline targets platform/SRE teams that need an explainable first-pass incident map and a reproducible way to test detection logic.

## Features

### MVP

- Ingest normalized span and signal observations through a typed API
- Construct a time-windowed service dependency graph
- Rank initiating service candidates using explainable evidence features
- Return a causal chain and confidence caveats for an incident window
- Deterministic seed scenario: a catalog timeout cascades through checkout and API gateway
- Replayable fixtures, unit tests, and machine-readable evaluation output

### Stretch

- OTLP collector adapter and Kafka partitioned ingestion
- Clock-skew estimation from parent/child spans
- Bayesian calibration from labeled incident postmortems
- Change events from deploy systems; topology drift detection
- Interactive graph UI and incident timeline
- Multi-tenant auth, retention controls, and signed audit exports

### Non-goals

- Automatically execute remediation or mutate production systems
- Claim root cause as fact; hypotheses stay probabilistic and evidence-linked
- Replace tracing, metrics, logs, paging, or human incident command
- Ingest secrets or full request/response bodies

## Advanced mechanism

For each incident window, Faultline creates a directed graph `upstream -> downstream`. Candidate initiators receive a normalized score:

`score = 0.40 * temporal_precedence + 0.30 * downstream_symptom_coverage + 0.20 * error_excess + 0.10 * evidence_quality`

Weights are explicit and configurable. Temporal precedence uses robust median onset times and a tolerance band for clock skew. Symptom coverage measures how much observed downstream failure is reachable from the candidate. Error excess compares the window to a baseline. Evidence quality discounts sparse or sampled signals. This is a heuristic baseline, not a causal guarantee; evaluation measures top-k recall and calibration against labeled incidents.

## Architecture

```mermaid
flowchart LR
  OT[OTLP / normalized signal sources] --> IN[Ingestion API]
  IN --> WAL[(Append-only observation log)]
  WAL --> AG[Window assembler]
  AG --> TG[Temporal evidence graph]
  TG --> SC[Explainable candidate scorer]
  SC --> API[Investigation API]
  API --> UI[Investigation console]
  SC --> EV[Replay and evaluation harness]
  EV --> LAB[(Labeled incident fixtures)]
```

MVP uses PostgreSQL for durable observations and synchronous analysis for small windows. The `Analyzer` interface isolates graph scoring so workers, a stream processor, or another storage engine can replace the local path later.

## Stack and tradeoffs

- **Python 3.12 + FastAPI + Pydantic:** fast iteration for graph algorithms and typed ingestion; tradeoff is lower raw throughput than a Rust collector.
- **PostgreSQL 16 + JSONB:** durable event records and queryable metadata; avoid premature specialized graph storage.
- **NetworkX:** readable MVP graph algorithms; replace with an indexed adjacency representation if profiling shows it dominates.
- **Docker Compose:** one-command local demo; production deployment is intentionally an operator choice.
- **pytest + deterministic fixtures:** useful regression signal; synthetic fixtures do not prove real-world causal validity.

## Quick start

```sh
cp .env.example .env
docker compose up --build
```

- API docs: http://localhost:8000/docs
- Readiness: http://localhost:8000/readyz
- Demo incident: `GET http://localhost:8000/api/v1/incidents/demo-cascade/analysis`
- Ingest one observation: `POST /api/v1/observations` (see `examples/observation.json`)

Local development:

```sh
cd services/api
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -e '.[dev]'
uvicorn faultline.main:app --reload
pytest
```

## Demo scenario

A slow `catalog` dependency begins timing out. `checkout` errors follow, then `gateway` retries amplify traffic and surface 5xx responses. The seed fixture provides dependency edges, onset times, baseline error rates, and sampled signal counts. The expected output ranks `catalog` first, explains the propagation path, and flags incomplete span coverage.

![Causal graph placeholder](docs/assets/causal-graph-placeholder.svg)

## API and module boundaries

- `POST /api/v1/observations` — validate and append one normalized observation; idempotent by `(source, source_event_id)`
- `POST /api/v1/incidents/{id}/analyze` — run analysis over an explicit UTC interval
- `GET /api/v1/incidents/{id}/analysis` — latest ranked hypotheses and evidence
- `GET /healthz`, `GET /readyz` — liveness and dependency readiness
- `faultline.ingest` — schema validation and deduplication boundary
- `faultline.graph` — topology and temporal evidence graph construction
- `faultline.scoring` — candidate features, score, explanation
- `faultline.repository` — storage contract and PostgreSQL adapter

## Data model

`observations` is append-only: `id UUID`, `incident_id`, `source`, `source_event_id`, `service`, `kind`, `occurred_at TIMESTAMPTZ`, `observed_at TIMESTAMPTZ`, `peer_service NULL`, `value DOUBLE PRECISION`, `attributes JSONB`, `UNIQUE(source, source_event_id)`. `analyses` stores `id UUID`, `incident_id`, `window_start`, `window_end`, `algorithm_version`, `created_at`, and `result JSONB`. UTC is required at the API boundary. Raw payloads are intentionally bounded and allowlisted.

## Security, reliability, and operations

- Bind API access behind authentication and tenant scoping before shared deployment.
- Validate service identifiers, event kinds, timestamps, and payload size; parameterize database queries.
- Do not store bodies, credentials, or arbitrary log text. Apply retention and deletion policies.
- Use idempotency constraints and append-only inputs; analyses are versioned and reproducible.
- Expose ingestion reject counts, analysis duration, graph size, missing-evidence ratio, and top-k confidence calibration.
- Bound every analysis window and graph size to protect CPU/memory; move large replay jobs to isolated workers.
- Production: TLS, secret manager, least-privilege DB roles, backups, migration gates, and rate limits.

## Failure modes and limitations

- **Clock skew:** onset order may be wrong; tolerate a configurable interval and report ambiguous ordering.
- **Missing/sampled telemetry:** graph connectivity and confidence degrade; absence is not evidence of health.
- **Retries:** can inflate downstream symptom counts; group by trace/request where available.
- **Concurrent faults:** a single-root ranking can be misleading; MVP reports candidates, later supports multi-cause sets.
- **Bad topology:** stale dependency edges distort reachability; future topology confidence must account for age.
- **Heuristic score:** feature weights are not causal probabilities; calibration requires representative labeled incidents.

## Evaluation plan

Benchmark labeled incidents with known initiating services and controlled perturbations. Report top-1/top-3 recall, mean reciprocal rank, Brier score after calibration, false attribution rate under clock skew, and p50/p95 analysis latency by graph size. Compare against earliest-error and highest-error-count baselines. Publish fixture generation seeds and run at least 30 randomized trials per perturbation. Do not claim operational effectiveness until evaluated on redacted, representative production incidents.

## Roadmap

1. MVP graph analyzer, normalized API, fixture corpus, and CI.
2. OTLP adapter, PostgreSQL repository implementation, migrations, and idempotent batch ingest.
3. Replay runner, clock-skew and sampling perturbations, baseline comparison report.
4. Worker queue, backpressure, tenant isolation, and retention controls.
5. UI evidence graph, human labels, and calibrated multi-cause hypotheses.
6. Production hardening, SLOs, security review, and public evaluation dataset.

## License

MIT. See [LICENSE](LICENSE).
