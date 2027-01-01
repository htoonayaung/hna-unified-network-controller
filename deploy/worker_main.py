"""Worker foundation: operational router jobs disabled by design."""
import os, time, pathlib
assert os.environ.get("HNA_WORKER_ENABLED", "false").lower() != "true", "worker jobs not approved"
pathlib.Path("/tmp/hna-worker-heartbeat").write_text("disabled\n")
while True:
    pathlib.Path("/tmp/hna-worker-heartbeat").touch()
    time.sleep(30)
