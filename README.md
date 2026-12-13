# IIoT Lab Infrastructure

Deployment, networking contracts, scenario orchestration and acceptance tests for the Debian-hosted OT simulation.

This repository is derived from the `iiot-ot-lab` reference project, but excludes Debian OS package installation, VM definitions, credentials, Raspberry Pi gateway provisioning, and cloud services.

The device programs belong in `iiot-lab-devices`; MQTT, the Modbus-to-MQTT collector and Wi-Fi receiver belong in `iiot-lab-gateway`; Node-RED and Wazuh Cloud integrations belong in `iiot-lab-cloud`.

The Scenario 1 baseline is deliberately insecure and must run only on an isolated laboratory network. Scenario 2 remains a documented future design until VLAN/DMZ/OT routing is fully implemented and tested.

See the deployment package and the documentation added in subsequent commits for installation instructions.
