import time
from datetime import datetime, timezone
from faultline.analysis import Observation, analyze

for size in (100, 1000, 5000):
    obs = [Observation(f"svc-{i}", "error", datetime.now(timezone.utc), .8, baseline=.01, sample_count=10) for i in range(size)]
    start = time.perf_counter(); analyze(obs); elapsed = time.perf_counter() - start
    print(f"observations={size:5d} elapsed_seconds={elapsed:.4f}")
