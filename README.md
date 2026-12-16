# IIoT Lab Infrastructure

Deploy the expanded factory simulation on an existing Debian VM. Application code and the published image belong to iiot-lab-devices. The Raspberry Pi broker/collector and cloud remain separate.

## Scenario 1 — insecure (implemented)

One flat operational Docker network, four independently routed Modbus addresses on port 5020, three MQTT publishers (camera, environment/ventilation, energy), autonomous process controller and separate researcher-only management plumbing. No VLANs, enterprise identity or secure MQTT configuration is implemented here.

## Deploy

Copy ansible/inventory.example.ini and ansible/group_vars/ot_simulation.example.yml to their untracked local equivalents if not already configured. Verify the Debian and Pi addresses. For the existing lab, set ot_bind_ip to 192.168.10.3, ot_mqtt_host to 192.168.10.1 and ot_mqtt_port to 1883 if those addresses are still accurate.

```bash
./lab.sh validate
./lab.sh preflight
./lab.sh deploy insecure -K
./lab.sh verify insecure -K
```

Ansible generates a persistent random simulation token on Debian. It is not printed or committed. Open the console on Debian at http://127.0.0.1:8080, or use SSH forwarding from Arch. Read the token on Debian from simulation/.sim-token in the deployment directory. See [deployment guide](docs/deployment.md).

The Pi broker must be running for full MQTT verification, but the autonomous plant can operate without it. For deliberately disconnected experiments run verify insecure with -e ot_verify_mqtt=false (explicitly skips telemetry verification).

Scenario 2 remains planned and not deployable. Deploy installs only the Debian lab-specific nftables exposure guard; Pi route setup remains a separate gateway operation. Stop the old simulation before changing the Docker bridge mode. Never expose the insecure Modbus or MQTT services to the public Internet.

[Architecture](docs/architecture.md) · [Interfaces](docs/interfaces.md) · [Limitations](docs/limitations.md)

## Raspberry Pi gateway orchestration

The gateway repository now runs directly on the Pi. Debian can invoke its local Ansible lifecycle over SSH using `./lab.sh gateway app|base|ovs verify|up|down`. See [gateway client](docs/gateway-client.md) for SSH setup and guarded network changes. Simulation commands remain independent.
