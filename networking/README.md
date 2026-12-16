# Network responsibilities

- OVS operational topology and lifecycle: [ovs/README.md](ovs/README.md).
- Docker experiment bridge: simulation/compose.yaml.
- Pi route remains 172.30.88.0/24 via Debian 192.168.10.3.
- No physical NIC is moved or reconfigured; secure trunk transport is
  deferred until verified on the real hardware.
- Pi AP, MQTT, firewall, IDS and future VLAN termination belong to
  iiot-lab-gateway.

See insecure/README.md and secure/README.md.
