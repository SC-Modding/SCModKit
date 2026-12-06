"""A stand-in for the Studio's helper that takes 2 s to start (as the onefile exe does on a first run: it unpacks and
the antivirus scans it), then answers every request. For sidecar_protocol.rs's slow start test."""
import json
import sys
import time

time.sleep(2.0)
for line in sys.stdin:
    request = json.loads(line)
    sys.stdout.write(json.dumps({"id": request["id"], "result": {"pong": True}}) + "\n")
    sys.stdout.flush()
