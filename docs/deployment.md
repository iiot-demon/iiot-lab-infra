# Scenario 1: Open vSwitch deployment

## Prerequisites

- Debian VM with rootful Docker Engine >= 24 and Compose >= 2.20,
  Docker's iptables firewall backend (DOCKER-USER chain), Python 3 and systemd.
- Existing dedicated OT interface 192.168.10.3/24, directly connected to
  Pi 192.168.10.1; no physical interface is moved to OVS.
- IPv4 forwarding already enabled. Preflight reports if absent.
- Pi route 172.30.88.0/24 via Debian, maintained by gateway base up.
- No conflicting routes or networks for 172.30.88.0/24 and 172.30.89.0/24.
- Ansible access to Debian and sudo. Published device image accessible from GHCR.
- Keep MQTT broker at 192.168.10.1:1883 for this fixed baseline.

## Migrate from Docker routed mode

Stop the old simulation using the previous version of its Compose files
before updating the checkout: `./lab.sh down`. Do not delete volumes or
the persistent private simulation token. Confirm
`docker network inspect iiot-ot-simulation_ot` reports no such network.
If you already updated your checkout, use the old Compose files or stop
the old project and explicitly remove its unused OT network after checking
that no endpoints remain. Do not remove unrelated Docker networks.

Set ot_bind_ip to 192.168.10.3 in existing local Ansible group vars;
it validates the dedicated interface, not a published port binding.

```bash
./lab.sh preflight
./lab.sh networking up insecure -K
./lab.sh networking verify insecure -K
./lab.sh deploy insecure -K
./lab.sh verify insecure -K
```

Networking up installs OVS and a dedicated nftables exposure guard, a
root-owned network manager, and a systemd reconciliation timer. It assigns
172.30.88.1/24 to ovs-ot. Eight operational containers receive an ot0 veth
interface, static IP/MAC and an explicit route to 192.168.10.0/24.
Their startup gate waits for that route and removal of the default IPv4
route before starting the application. Docker still owns the management
network and aliases. The controller resolves the four operational names
using Compose extra_hosts.

The timer repairs container attachment after restarts, typically within
several seconds; it also restores runtime bridge addressing after reboot.
Inspect errors with:
```bash
sudo journalctl -u iiot-ovs-reconcile.service -n 100
sudo ovs-vsctl show
sudo ovs-ofctl dump-ports ovs-ot
sudo nft list table inet iiot_ot_guard
sudo iptables -S IIOT_OVS
```

The lab-specific nftables rules restrict routed access to the dedicated
transit and allow Modbus and MQTT plus stateful returns. A dedicated
IIOT_OVS chain is inserted at the beginning of Docker's DOCKER-USER chain
to permit those scoped flows despite Docker's default forwarding drop.
Review these exceptions against your existing host firewall. No global
ruleset flush, NAT setup or default-policy changes are performed. Native
Docker nftables backend is not supported. The guard remains installed
after teardown. These are containment measures, not secure scenario VLANs.

## Verification and shutdown

Verify tests all ten application services, eight OVS endpoints, direct
Modbus at port 5020, the private loopback console, token enforcement and
fresh MQTT telemetry. Pi app verify issues Modbus reads from the actual
gateway container. For intentional broker outages pass
`-e ot_verify_mqtt=false`.

Access the console on Debian at 127.0.0.1:8080, or tunnel via SSH:
```bash
ssh -N -L 8080:127.0.0.1:8080 vboxuser@192.168.10.3
```
Read the private token locally in simulation/.sim-token, not in public logs.

```bash
./lab.sh down -K
./lab.sh networking down insecure --confirm-network-down -K
```

Network teardown refuses running lab containers and unowned ports. It
stops reconciliation and removes only the owned bridge and scoped
forwarding chain; OVS daemon, packages and protective nftables guard stay.
If teardown refuses, inspect the reported collision before retrying.
Keep the dedicated transit configured while tearing down forwarding rules.
Do not run raw Compose without the installed OVS lifecycle.
