from dataclasses import dataclass
from datetime import datetime
from typing import Literal

Kind = Literal["error", "latency", "dependency", "deploy"]

@dataclass(frozen=True)
class Observation:
    service: str
    kind: Kind
    occurred_at: datetime
    value: float = 1.0
    peer_service: str | None = None
    baseline: float = 0.0
    sample_count: int = 1


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def analyze(observations: list[Observation], *, skew_tolerance_seconds: float = 30.0) -> dict:
    """Rank candidate initiators using transparent graph and temporal evidence."""
    services = {o.service for o in observations}
    edges = {(o.service, o.peer_service) for o in observations if o.kind == "dependency" and o.peer_service}
    # Normalize direction so a dependency observation(service=caller, peer=callee)
    # produces a propagation edge callee -> caller.
    edges = {(callee, caller) for caller, callee in edges}
    symptom_times: dict[str, list[datetime]] = {}
    excess: dict[str, float] = {}
    sample: dict[str, int] = {}
    for o in observations:
        if o.kind in ("error", "latency"):
            symptom_times.setdefault(o.service, []).append(o.occurred_at)
            excess[o.service] = max(excess.get(o.service, 0.0), max(0.0, o.value - o.baseline))
            sample[o.service] = sample.get(o.service, 0) + max(0, o.sample_count)
    if not symptom_times:
        return {"algorithm_version": "0.1.0", "hypotheses": [], "caveats": ["No error or latency observations in window."]}
    onset = {s: min(ts) for s, ts in symptom_times.items()}
    max_excess = max(excess.values(), default=0.0) or 1.0
    max_samples = max(sample.values(), default=0) or 1
    result = []
    for candidate in sorted(services):
        reachable = {candidate}
        changed = True
        while changed:
            changed = False
            for source, target in edges:
                if source in reachable and target not in reachable:
                    reachable.add(target); changed = True
        observed = set(symptom_times)
        covered = reachable & observed
        if candidate not in observed:
            continue
        earliest = min(onset.values())
        delta = (onset[candidate] - earliest).total_seconds()
        temporal = 1.0 if delta <= skew_tolerance_seconds else max(0.0, 1.0 - delta / 300.0)
        coverage = len(covered) / max(1, len(observed))
        error_excess = _clamp(excess.get(candidate, 0.0) / max_excess)
        evidence_quality = _clamp(sample.get(candidate, 0) / max_samples)
        score = .40 * temporal + .30 * coverage + .20 * error_excess + .10 * evidence_quality
        path = sorted(covered, key=lambda s: (onset.get(s), s))
        result.append({"service": candidate, "score": round(score, 4), "features": {
            "temporal_precedence": round(temporal, 4), "symptom_coverage": round(coverage, 4),
            "error_excess": round(error_excess, 4), "evidence_quality": round(evidence_quality, 4)},
            "evidence": {"onset": onset[candidate].isoformat(), "reachable_symptoms": path,
                         "sample_count": sample.get(candidate, 0)}})
    result.sort(key=lambda x: (-x["score"], x["service"]))
    caveats = []
    if any(sample.get(s, 0) < 3 for s in symptom_times): caveats.append("Sparse samples reduce evidence quality.")
    if len(result) > 1 and abs(result[0]["score"] - result[1]["score"]) < .05:
        caveats.append("Top candidates are close; ordering is ambiguous.")
    return {"algorithm_version": "0.1.0", "hypotheses": result, "caveats": caveats}
