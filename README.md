# IIoT Lab Infrastructure

Deployment, networking contracts, scenario orchestration and acceptance tests for the **Debian-hosted OT simulation**.

This repository is derived from the uploaded `iiot-ot-lab` reference project. It deliberately **does not duplicate application implementations**. The device programs (`device.py`, `plant.py`, `demo_controller.py`, PLC ST program and Android app) belong in `iiot-lab-devices`. MQTT, the Modbus-to-MQTT collector and Wi-Fi receiver run on the Raspberry Pi and belong in `iiot-lab-gateway`. Node-RED and Wazuh Cloud integrations belong in `iiot-lab-cloud`.

**Out of scope here:** Debian OS package installation, Docker Engine installation, VirtualBox/VM definitions, credentials, and Pi/cloud provisioning.

## Status

- **Scenario 1 — insecure:** deployable *on an existing Debian VM* using the published device image from `iiot-lab-devices`. Four Modbus TCP endpoints can be published on a designated isolated OT interface. `demo-controller` is enabled only on request.
- **Scenario 2 — hardened:** scenario manifest and network/security requirements are documented; real VLAN/DMZ/OT routing must be implemented and verified with `iiot-lab-gateway`. `lab.sh` deliberately refuses to claim this scenario is deployed yet.
- **PLC control:** OpenPLC v4 starts, but the upstream Modbus master plugin and ST mapping are **not automatically configured**. For a working control-loop demonstration, start with `OT_CONTROLLER=demo`. Do not run both controllers simultaneously.

## First use

```bash
# On your Arch controller, with Ansible available:
cp ansible/inventory.example.ini ansible/inventory.ini
# edit ansible/inventory.ini to use a real reachable Debian SSH address
cp ansible/group_vars/ot_simulation.example.yml ansible/group_vars/ot_simulation.yml
# set ot_bind_ip to the VM's dedicated OT-interface address (NOT the internet uplink)

./lab.sh preflight
./lab.sh deploy insecure
./lab.sh verify insecure
./lab.sh down
```

The simulation runs the published `ghcr.io/iiot-demon/iiot-lab-devices:main` image, so Docker no longer needs filesystem permissions outside this repository. On Debian your checkout is `~/iiot-project/iiot-lab-infra`; set `ot_deploy_root` accordingly. The GHCR image must first be published successfully, and its package must be accessible. Pin by digest for a reproducible release.

If you want only to validate files locally, run `./lab.sh validate` (requires Python 3 and PyYAML).

**Security:** intentionally plaintext Modbus and deliberately exposed actuator test ports exist only for the isolated laboratory. In `ansible/group_vars/ot_simulation.yml`, `ot_bind_ip` defaults to `127.0.0.1`; change it only after confirming physical isolation. Never forward these ports to the public Internet.

Read [deployment](docs/deployment.md), [architecture](docs/architecture.md), [interfaces](docs/interfaces.md), and [limitations](docs/limitations.md).
