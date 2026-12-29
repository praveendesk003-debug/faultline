from datetime import datetime, timezone, timedelta
from faultline.analysis import Observation, analyze


def fixture():
    t = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return [Observation("gateway", "dependency", t, peer_service="checkout"),
            Observation("checkout", "dependency", t, peer_service="catalog"),
            Observation("catalog", "error", t, .9, baseline=.01, sample_count=20),
            Observation("checkout", "error", t + timedelta(minutes=1), .7, baseline=.01, sample_count=10),
            Observation("gateway", "error", t + timedelta(minutes=2), .6, baseline=.01, sample_count=10)]


def test_upstream_candidate_ranks_first_with_evidence():
    result = analyze(fixture())
    assert result["hypotheses"][0]["service"] == "catalog"
    assert "gateway" in result["hypotheses"][0]["evidence"]["reachable_symptoms"]
    assert 0 <= result["hypotheses"][0]["score"] <= 1


def test_no_symptoms_returns_empty_hypotheses():
    result = analyze([Observation("db", "dependency", datetime.now(timezone.utc), peer_service="api")])
    assert result["hypotheses"] == []


def test_ambiguous_candidates_are_disclosed():
    t = datetime.now(timezone.utc)
    result = analyze([Observation("a", "error", t, 1, sample_count=10),
                      Observation("b", "error", t, 1, sample_count=10)])
    assert any("ambiguous" in c for c in result["caveats"])
