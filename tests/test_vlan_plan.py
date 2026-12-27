import unittest
from unittest.mock import patch
from ot import endpoints as e


class TestVlans(unittest.TestCase):
    def test_scenario_one_stays_flat(self):
        with patch.object(e, "SECURE", False):
            for spec in e.topology()["devices"].values():
                self.assertNotIn("vlan", spec)
                self.assertTrue(spec["ip"].startswith("172.30.88."))

    def test_access_ports_and_return_routes(self):
        with patch.object(e, "SECURE", True):
            devices = e.topology()["devices"]
        self.assertEqual(len(set(d["ofport"] for d in devices.values())), 8)
        for name, spec in devices.items():
            zone = 20 if name == "process-controller" else 30 if name in ("camera","environment","energy") else 10
            subnet = 88 if zone == 10 else zone
            self.assertEqual(spec["vlan"], zone)
            self.assertEqual(spec["ip"], f"172.30.{subnet}.{spec['ofport']-1000}/24")
            self.assertEqual(spec["via"], f"172.30.{subnet}.1")
            self.assertEqual(spec["route"], "172.30.20.40/32" if zone == 10 else "172.30.88.0/24")
