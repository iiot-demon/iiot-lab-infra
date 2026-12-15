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
        expected = {'temperature', 'level', 'heater', 'valve', 'plant', 'process-controller', 'camera', 'environment', 'energy', 'management'}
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

    def test_process_controller_is_always_enabled(self):
        controller = self.base['services']['process-controller']
        self.assertNotIn('profiles', controller)
        self.assertNotIn('ports', controller)
        self.assertEqual(['python', 'demo_controller.py'], controller['command'])
        self.assertNotIn('volumes', self.base)

    def test_experiment_network_and_interfaces(self):
        services = self.base['services']
        self.assertEqual('172.30.89.0/24', self.base['networks']['management']['ipam']['config'][0]['subnet'])
        self.assertEqual(['management'], services['management']['networks'])
        self.assertEqual({'management'}, set(services['plant']['networks']))
        self.assertEqual(['ot'], services['process-controller']['networks'])
        self.assertEqual({'temperature', 'level', 'heater', 'valve', 'management'},
                         set(self.insecure['services']))
        self.assertEqual(['127.0.0.1:${SIM_MANAGEMENT_PORT:-8080}:8080/tcp'],
                         self.insecure['services']['management']['ports'])
        for name in ('temperature', 'level', 'heater', 'valve', 'camera', 'environment', 'energy'):
            service = services[name]
            self.assertEqual({'ot', 'management'}, set(service['networks']))
            mgmt = service['networks']['management']
            self.assertEqual(mgmt['ipv4_address'], service['environment']['SIM_HTTP_BIND'])
            self.assertIn(name + '-mgmt', mgmt['aliases'])
            self.assertIn('SIM_TOKEN', service['environment'])
            self.assertNotIn('ports', service)

    def test_iot_publishers_use_external_broker(self):
        for name in ('camera', 'environment', 'energy'):
            service = self.base['services'][name]
            self.assertEqual(['python', 'iot_device.py', name], service['command'])
            self.assertEqual('${OT_MQTT_HOST:-192.168.10.1}', service['environment']['MQTT_HOST'])
            self.assertEqual('${OT_MQTT_PORT:-1883}', service['environment']['MQTT_PORT'])

    def test_version_pin(self):
        versions = yaml.safe_load((ROOT / 'versions.yml').read_text())
        ref = versions['device_source_ref']
        self.assertTrue(versions['simulated_device_image'].endswith(':sha-' + ref[:7]))
        self.assertIn(versions['simulated_device_image'], self.base['x-device']['image'])

    def test_scenario_manifests(self):
        insecure = yaml.safe_load((ROOT / 'scenarios/insecure.yml').read_text())
        secure = yaml.safe_load((ROOT / 'scenarios/secure.yml').read_text())
        self.assertEqual(insecure['status'], 'deployable_with_prerequisites')
        self.assertEqual(secure['status'], 'planned_not_deployable')


if __name__ == '__main__':
    unittest.main()
