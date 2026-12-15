"""Executed inside the management service; no writes or secret output."""
import os
from sim_http import request_json

for name in ("temperature", "level", "heater", "valve", "camera", "environment", "energy"):
    state = request_json("127.0.0.1:8080", f"/api/{name}/truth",
                         token=os.environ["SIM_TOKEN"])
    if not isinstance(state, dict) or "name" not in state:
        raise RuntimeError(f"invalid management response for {name}")
    print(f"{name}: authenticated ground truth available")
