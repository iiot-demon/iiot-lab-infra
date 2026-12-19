"""Static contract for the local VXLAN path."""
import unittest
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]

class VxlanConfigTests(unittest.TestCase):
    def test_combined_insecure_startup(self):
        import configparser
        config = configparser.ConfigParser()
        config.read(ROOT / "insecure/ansible.cfg")
        self.assertEqual(["../debian-host/host.ini", "../ovs-host/inventory.ini", "../ot/host.ini"],
                         [s.strip() for s in config["defaults"]["inventory"].split(",")])
        plays = yaml.safe_load((ROOT / "insecure/up.yaml").read_text())
        self.assertTrue(plays[0]["any_errors_fatal"])
        self.assertEqual(["../debian-host/playbooks/up.yaml", "../ovs-host/playbooks/up.yaml",
                          "../ovs-host/playbooks/verify.yaml", "../ot/playbooks/up.yaml"],
                         [p["ansible.builtin.import_playbook"] for p in plays[1:]])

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
            self.assertEqual("../tasks/docker.yaml", play["pre_tasks"][0]["ansible.builtin.import_tasks"])
            block = play["tasks"][0]
            self.assertIn("ot_effective_docker_host", block["environment"])
            for task in block["block"]:
                if "ot_compose_argv" in str(task) or "[docker," in str(task):
                    # Endpoint commands remain privileged; only Docker application tasks switch user.
                    if "ot_compose_argv" in str(task):
                        self.assertIn("ot_docker_rootless", task["become"])
        selection = yaml.safe_load((ROOT / "ot/tasks/docker.yaml").read_text())
        self.assertFalse(selection[0]["become"])
        self.assertTrue(any("local Unix Docker socket" in task["name"] for task in selection))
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
