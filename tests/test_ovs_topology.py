import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import subprocess

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ovs_manager", ROOT / "networking/ovs/manager.py")
manager = importlib.util.module_from_spec(spec)
spec.loader.exec_module(manager)

class TopologyTests(unittest.TestCase):
    def test_valid(self):
        data = manager.topology(ROOT / "networking/ovs/topology.json")
        self.assertEqual(8, len(data["devices"]))

    def test_duplicate_address_rejected(self):
        data = manager.topology(ROOT / "networking/ovs/topology.json")
        data["devices"]["level"]["ip"] = data["devices"]["temperature"]["ip"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "topology.json"
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                manager.topology(path)

    def test_teardown_cli_requires_confirmation(self):
        result = subprocess.run(["bash", str(ROOT / "lab.sh"), "networking", "down", "insecure"], capture_output=True, text=True)
        self.assertEqual(2, result.returncode)
        self.assertIn("--confirm-network-down", result.stderr)
