from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from .analysis import Observation, analyze

app = FastAPI(title="Faultline", version="0.1.0", description="Explainable causal incident reconstruction")

class ObservationIn(BaseModel):
    incident_id: str = Field(min_length=1, max_length=100)
    source: str = Field(min_length=1, max_length=100)
    source_event_id: str = Field(min_length=1, max_length=200)
    service: str = Field(min_length=1, max_length=200, pattern=r"^[a-zA-Z0-9_.-]+$")
    kind: str = Field(pattern="^(error|latency|dependency|deploy)$")
    occurred_at: datetime
    value: float = Field(default=1, ge=0, le=1e12)
    baseline: float = Field(default=0, ge=0, le=1e12)
    peer_service: str | None = Field(default=None, max_length=200)
    sample_count: int = Field(default=1, ge=0, le=1000000)

# Deterministic fixture: catalog degradation propagates to checkout then gateway.
_DEMO = [
    Observation("gateway", "dependency", datetime(2026, 1, 1, tzinfo=timezone.utc), peer_service="checkout"),
    Observation("checkout", "dependency", datetime(2026, 1, 1, tzinfo=timezone.utc), peer_service="catalog"),
    Observation("catalog", "error", datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc), 0.92, baseline=.02, sample_count=20),
    Observation("checkout", "error", datetime(2026, 1, 1, 12, 1, tzinfo=timezone.utc), 0.74, baseline=.01, sample_count=16),
    Observation("gateway", "error", datetime(2026, 1, 1, 12, 2, tzinfo=timezone.utc), 0.65, baseline=.01, sample_count=30),
]
_observations: dict[str, list[Observation]] = {"demo-cascade": _DEMO}
_seen: set[tuple[str, str]] = set()

@app.get("/healthz")
def healthz(): return {"status": "ok"}

@app.get("/readyz")
def readyz(): return {"status": "ready", "storage": "in-memory-demo"}

@app.post("/api/v1/observations", status_code=202)
def ingest(body: ObservationIn):
    key = (body.source, body.source_event_id)
    if key in _seen:
        return {"accepted": True, "duplicate": True}
    if body.kind == "dependency" and not body.peer_service:
        raise HTTPException(422, "dependency observations require peer_service")
    _seen.add(key)
    obs = Observation(body.service, body.kind, body.occurred_at.astimezone(timezone.utc), body.value,
                      body.peer_service, body.baseline, body.sample_count)
    _observations.setdefault(body.incident_id, []).append(obs)
    return {"accepted": True, "duplicate": False}

@app.post("/api/v1/incidents/{incident_id}/analyze")
def run_analysis(incident_id: str):
    items = _observations.get(incident_id)
    if items is None: raise HTTPException(404, "incident has no observations")
    return {"incident_id": incident_id, **analyze(items)}

@app.get("/api/v1/incidents/{incident_id}/analysis")
def get_analysis(incident_id: str):
    items = _observations.get(incident_id)
    if items is None: raise HTTPException(404, "incident has no observations")
    return {"incident_id": incident_id, **analyze(items)}
