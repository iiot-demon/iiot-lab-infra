# Scenario 2 — planned network hardening

This topology must be implemented and tested together with `iiot-lab-gateway`.

- OT and IoT access segments; management and (if justified) industrial DMZ as separate trust zones.
- Route traffic through gateway enforcement (nftables/physical or virtual switch). A Docker bridge by itself is **not** an 802.1Q VLAN.
- Collector access to the four Modbus ports should be explicitly allowlisted at the gateway/OT boundary. Cloud and general Wi-Fi clients must not connect directly to Modbus.
- Security monitoring needs traffic visibility; same-subnet traffic may bypass the gateway.
- Prevent bypass paths through the Debian VM's NAT/management interface.
- Re-run the exact same connectivity and process-control functional checks, then demonstrate denied unauthorized access from a controlled test host.

**Not implemented**: VLAN scripts, Open vSwitch configuration, Pi firewall rules and DMZ placement. They require a verified topology and should never be represented as active by a scenario switch that only changes Compose labels.
