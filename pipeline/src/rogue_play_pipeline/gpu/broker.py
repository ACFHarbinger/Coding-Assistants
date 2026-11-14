"""Private stdio bridge: keep one LeasePool alive outside the control process."""

from __future__ import annotations

import json
import sys

from rogue_play_pipeline.gpu import GpuError, LeaseError, LeasePool


def serve(pool: LeasePool, reader, writer) -> None:
    """JSON lines only. Injectable streams and pool permit offline tests."""
    for line in reader:
        try:
            request = json.loads(line)
            operation = request["op"]
            if operation == "request":
                lease = pool.request(request["spec"])
                result = {"lease_id": lease.lease_id, "device_ids": list(lease.device_ids),
                          "cuda_visible_devices": lease.cuda_visible_devices,
                          "warnings": list(lease.warnings)}
            elif operation in {"heartbeat", "process_exited", "release"}:
                lease = getattr(pool, operation)(request["lease_id"])
                result = {"lease_id": lease.lease_id, "state": lease.state}
            elif operation == "snapshot":
                result = pool.snapshot()
            else:
                raise ValueError("unknown broker operation")
            response = {"ok": True, "result": result}
        except (GpuError, LeaseError, ValueError, KeyError, TypeError) as exc:
            response = {"ok": False, "error": str(exc)}
        writer.write(json.dumps(response) + "\n")
        writer.flush()


def main(argv: list[str]) -> int:
    if argv:
        raise ValueError("gpu-broker takes no arguments")
    # Inventory is local nvidia-smi only, and is never queried by tests.
    serve(LeasePool(), sys.stdin, sys.stdout)
    return 0
