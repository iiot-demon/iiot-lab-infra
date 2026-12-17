"""Static contract for the local VXLAN path."""
import unittest
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]

class VxlanConfigTests(unittest.TestCase):
    def test_override_covers_operational_endpoints(self):
        import json
        devices = json.loads((ROOT / "networking/ovs/topology.json").read_text())["devices"]
        override = yaml.safe_load((ROOT / "simulation/compose.vxlan.yaml").read_text())["services"]
        self.assertEqual(set(devices), set(override))
        for service in override.values():
            self.assertEqual("vxlan", service["environment"]["OT_LINK_MODE"])
        for name in ("camera", "environment", "energy"):
            self.assertIn("172.30.88.1", override[name]["environment"]["MQTT_HOST"])

    def test_startup_gate_compiles(self):
        base = yaml.safe_load((ROOT / "simulation/compose.yaml").read_text())
        gate = base["x-operational"]["entrypoint"][-1]
        compile(gate, "startup gate", "exec")
        self.assertIn("00581EAC", gate)
        self.assertIn("000AA8C0", gate)
