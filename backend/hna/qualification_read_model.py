"""Read-only projection of the existing HNA-008A evidence contract."""
import json
from datetime import datetime, timezone
from pathlib import Path


def qualification_observation(path: Path | None) -> dict:
    unavailable = {"state": "UNAVAILABLE", "operational": False,
                   "observation": None}
    if path is None:
        return unavailable
    try:
        with path.open(encoding="utf-8") as stream:
            evidence = json.load(stream)
        if evidence["schema"] != "hna.008a.live_evidence/1":
            return unavailable
        provenance = evidence["provenance"]
        if provenance not in {"live", "fixture", "synthetic"}:
            return unavailable
        metrics, cycles = evidence["metrics"], evidence["cycles"]
        if not metrics or len(metrics) != len(cycles):
            return unavailable
        metric, cycle = metrics[-1], cycles[-1]
        observed = datetime.fromisoformat(metric["ts"].replace("Z", "+00:00"))
        if observed.utcoffset() is None:
            return unavailable
        age = (datetime.now(timezone.utc) - observed).total_seconds()
        if age < 0:
            return unavailable
        fields = ("trusted_devices", "node_count", "directed_link_count",
                  "physical_link_count", "tunnel_count")
        counts = {key: cycle[key] for key in fields}
        if any(type(value) is not int or value < 0 for value in counts.values()):
            return unavailable
        if type(cycle["healthy"]) is not bool:
            return unavailable
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError):
        return unavailable
    # Recorded evidence cannot establish current operational health.
    return {
        "state": "STALE" if provenance == "live" else "SYNTHETIC",
        "operational": False,
        "observation": {"observed_at": observed.isoformat(),
                        "provenance": provenance,
                        "healthy_at_collection": cycle["healthy"],
                        **counts},
    }
