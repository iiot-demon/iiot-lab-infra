# IIoT Lab Infrastructure

## Staged startup on the Debian VM

Run the parent project's `bash up.sh prepare`, `bash up.sh` (insecure)
or `bash up.sh secure` from the Debian console as the Docker user.
This repository owns Debian preparation, OT teardown, and secure networking.
It uses your existing local Docker context for both OT and cloud.
No system Docker installation is needed for rootless deployments.

    net=(-i debian-host/host.ini -i ovs-host/inventory.ini)
    ansible-playbook "${net[@]}" prepare.yaml -K
    # Network maintenance only after stopping OT and checking the Pi
    ansible-playbook "${net[@]}" secure/network/debian-up.yaml -K
    ansible-playbook "${net[@]}" secure/network/debian-verify.yaml -K


Debian VM hosts the autonomous simulated factory. The operational network is
owned by Open vSwitch; Docker manages applications and the private experiment
network. Raspberry Pi retains the routed edge gateway and cloud integration.

## Scenario 1 — insecure (OVS baseline)

- Flat OVS bridge ovs-ot, 172.30.88.0/24, eight static device IPs/MACs.
- Autonomous process-controller communicates locally with Modbus sensors
  and actuators; no Raspberry Pi or IT dependency.
- Camera, environmental and energy devices publish MQTT to Pi.
- Private Docker management network 172.30.89.0/24 remains separate.
- No VLANs, enterprise identity or secure MQTT implementation yet.

## Complete local VXLAN startup

Use the [insecure Ansible entry point](insecure/README.md) instead of the legacy routed workflow:

```bash
cd insecure
ansible-playbook up.yaml -K
```

## Legacy lifecycle

Stop the old routed Docker simulation **before updating the checkout**.
See [migration and deployment](docs/deployment.md) for prerequisites.

```bash
./lab.sh preflight
./lab.sh networking up insecure -K
./lab.sh networking verify insecure -K
./lab.sh deploy insecure -K
./lab.sh verify insecure -K
```

Shutdown in reverse order:
```bash
./lab.sh down -K
./lab.sh networking down insecure --confirm-network-down -K
```

Pi broker must run for full MQTT verification. Use
`./lab.sh verify insecure -K -e ot_verify_mqtt=false` for an intentional
broker outage. This does not certify MQTT.

[OVS lifecycle](networking/ovs/README.md) · [Architecture](docs/architecture.md)
· [Interfaces](docs/interfaces.md) · [Limitations](docs/limitations.md)

## Raspberry Pi gateway orchestration

Debian invokes the Pi-local lifecycle over SSH via
`./lab.sh gateway app|base|ovs verify|up|down`. See
[gateway client](docs/gateway-client.md). The Pi static route remains
172.30.88.0/24 via 192.168.10.3. Scenario 2 remains planned and not deployable.

## Debian cloud VXLAN simulation

See [local cloud VXLAN workflow](docs/cloud-vxlan.md) for the separate cloud network and coordinated Ansible deployment.
