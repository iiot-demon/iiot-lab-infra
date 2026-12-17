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
        self.assertEqual(set(devices) | {"plant", "management"}, set(override))
        for name, service in override.items():
            self.assertEqual("", service["environment"]["SIM_TOKEN"])
            self.assertEqual("1", service["environment"]["SIM_LOCAL_UNAUTHENTICATED"])
            if name in devices:
                self.assertEqual("vxlan", service["environment"]["OT_LINK_MODE"])
        for name in ("camera", "environment", "energy"):
            self.assertIn("172.30.88.1", override[name]["environment"]["MQTT_HOST"])

    def test_startup_gate_compiles(self):
        base = yaml.safe_load((ROOT / "simulation/compose.yaml").read_text())
        gate = base["x-operational"]["entrypoint"][-1]
        compile(gate, "startup gate", "exec")
        self.assertIn("00581EAC", gate)
        self.assertIn("000AA8C0", gate)

    def test_playbooks_and_helper_parse(self):
        import py_compile
        import tempfile
        self.assertFalse(list((ROOT / "ot").glob("*.sh")))
        for name in ("up", "verify", "down", "attach-device", "verify-device", "detach-device"):
            play = yaml.safe_load((ROOT / "ot/playbooks" / (name + ".yaml")).read_text())[0]
            self.assertEqual("ot", play["hosts"])
            self.assertTrue(play["tasks"])
        with tempfile.TemporaryDirectory() as tmp:
            py_compile.compile(str(ROOT / "ot/endpoints.py"), cfile=str(Path(tmp) / "endpoints.pyc"), doraise=True)

    def test_effective_compose_if_available(self):
        import subprocess
        import shutil
        if not shutil.which("docker"):
            self.skipTest("Docker not installed")
        if subprocess.run(["docker", "compose", "version"], capture_output=True).returncode:
            self.skipTest("Docker Compose not installed")
        cmd = ["docker", "compose", "--env-file", str(ROOT / "simulation/.env.example")]
        for name in ("compose.yaml", "compose.insecure.yaml", "compose.vxlan.yaml"):
            cmd += ["-f", str(ROOT / "simulation" / name)]
        subprocess.run(cmd + ["config", "--quiet"], check=True)
