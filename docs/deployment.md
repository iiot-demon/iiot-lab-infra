# Scenario 1: routed OT deployment

## Prerequisites

- Debian VM with rootful Docker Engine >= 28.0 and Compose >= 2.33.1.
- Debian dedicated OT interface 192.168.10.3/24, directly connected to Pi 192.168.10.1.
- IPv4 forwarding on Debian (Docker normally enables it); preflight reports if absent.
- Pi route 172.30.88.0/24 via 192.168.10.3 managed by gateway base up.
- No conflicting routes or Docker networks for 172.30.88.0/24 and 172.30.89.0/24.
- Ansible access to Debian with sudo for installing the lab nftables guard.
- Published device image accessible from GHCR. Modbus still uses 5020/tcp.

## Migrate and deploy

Stop the old simulation first with `./lab.sh down` (no volume deletion).
Existing NAT bridge networks cannot be modified in place; deployment refuses
to overwrite them. Stop the Pi application stack before updating its base route.

Copy ansible/group_vars/ot_simulation.example.yml to ot_simulation.yml if
needed; set ot_bind_ip to 192.168.10.3 (legacy variable now validates the
Debian address, not a host port binding). Keep existing private token.

```bash
./lab.sh preflight
./lab.sh deploy insecure -K
./lab.sh verify insecure -K
```

Deployment installs a dedicated nftables table and persistent systemd service
to prevent routed OT traffic from entering via unrelated interfaces or leaving
via unrelated interfaces. It does not replace host firewall policies, enable
the secure scenario or guarantee isolation from other OT clients. It leaves
the protective guard installed when simulation containers are stopped. Inspect
with sudo nft list table inet iiot_ot_guard. Do not flush the host ruleset.
If a firewall manager reloads rules, verify this table and restart
iiot-ot-guard.service before using the lab. Only use the routed bridge in the
controlled lab; do not advertise this route publicly.

The OT bridge is br-iiot-ot, subnet 172.30.88.0/24; each Modbus server is
directly reachable on its own IP and port 5020. No host port mappings for
Modbus. Docker routed mode preserves container IPv4 addresses. The separate
management bridge is unchanged; console remains loopback-only.

## Management and verification

Deploy preserves simulation/.sim-token and renders simulation/.env mode 0600.
Use SSH forwarding to access the console from Arch:
```bash
ssh -N -L 8080:127.0.0.1:8080 vboxuser@192.168.10.3
```
Read the token locally on Debian, not in public logs. Verify tests ten
services, read-only Modbus at individual addresses, loopback console, token
enforcement and fresh MQTT telemetry. Pi app verify tests Modbus from the
actual gateway collector container. Use -e ot_verify_mqtt=false only for
intentional broker outages. Manual Compose deployment is not recommended
without installing and validating the exposure guard first.

Shutdown: ./lab.sh down (preserves token and data). No global firewall flush,
package removal or forwarding disable on shutdown.
