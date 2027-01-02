"""Explicit local ingestion of the poller's atomically published snapshot."""
import argparse
import json
import os
from pathlib import Path

from .persistence.live_observations import LiveObservationStore


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    store = LiveObservationStore.from_url(os.environ["HNA_DATABASE_URL"])
    with args.snapshot.open(encoding="utf-8") as stream:
        snapshot = json.load(stream)
    inserted, normalized = store.ingest(snapshot)
    print(json.dumps({"inserted": inserted, "mode": normalized["mode"],
                      "collected_at": normalized["collected_at"]}))


if __name__ == "__main__":
    main()
