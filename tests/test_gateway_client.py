import subprocess
import unittest
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]

class GatewayClientTests(unittest.TestCase):
    def run_client(self, *args):
        env = dict(os.environ)
        env.pop("GATEWAY_HOST", None)
        return subprocess.run(["bash", str(ROOT / "scripts/gateway-client.sh"), *args],
                              env=env, text=True, capture_output=True)

    def test_teardown_requires_confirmation(self):
        for layer in ("base", "ovs"):
            result = self.run_client(layer, "down")
            self.assertEqual(result.returncode, 2)
            self.assertIn("--confirm-network-down", result.stderr)

    def test_base_up_requires_explicit_management_host(self):
        result = self.run_client("base", "up")
        self.assertEqual(result.returncode, 2)
        self.assertIn("GATEWAY_HOST", result.stderr)
