"""Static scenario contract tests. No Docker or live devices required."""
import unittest
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]


class ComposeContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = yaml.safe_load((ROOT / 'simulation/compose.yaml').read_text())
        cls.insecure = yaml.safe_load((ROOT / 'simulation/compose.insecure.yaml').read_text())

    def test_device_services_and_explicit_ot_network(self):
        expected = {'openplc', 'temperature', 'level', 'heater', 'valve', 'plant', 'demo-controller'}
        self.assertEqual(expected, set(self.base['services']))
        self.assertEqual('172.30.88.0/24', self.base['networks']['ot']['ipam']['config'][0]['subnet'])

    def test_remote_device_image_without_build_context(self):
        image = self.base['x-device']['image']
        self.assertIn('ghcr.io/iiot-demon/iiot-lab-devices', image)
        self.assertNotIn('build', self.base['x-device'])

    def test_gateway_cloud_are_not_deployed_on_ot_vm(self):
        forbidden = {'mqtt-broker', 'mqtt-publisher', 'phone-accelerometer', 'it-cloud'}
        self.assertFalse(forbidden & set(self.base['services']))

    def test_modbus_ports_are_explicit_and_distinct(self):
        expected = {'temperature': 15020, 'level': 15021, 'heater': 15030, 'valve': 15031}
        for name, port in expected.items():
            bindings = self.insecure['services'][name]['ports']
            self.assertEqual(1, len(bindings))
            self.assertIn(f':{port}:5020/tcp', bindings[0])
            self.assertTrue(bindings[0].startswith('${OT_BIND_IP:-127.0.0.1}:'))

    def test_openplc_api_is_not_modbus_port(self):
        self.assertIn('127.0.0.1:8443:8443', self.base['services']['openplc']['ports'])

    def test_demo_controller_is_opt_in(self):
        self.assertEqual(['demo'], self.base['services']['demo-controller']['profiles'])

    def test_scenario_manifests(self):
        insecure = yaml.safe_load((ROOT / 'scenarios/insecure.yml').read_text())
        secure = yaml.safe_load((ROOT / 'scenarios/secure.yml').read_text())
        self.assertEqual(insecure['status'], 'deployable_with_prerequisites')
        self.assertEqual(secure['status'], 'planned_not_deployable')


if __name__ == '__main__':
    unittest.main()
