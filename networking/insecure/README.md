# Scenario 1 — flat OVS

Debian 192.168.10.3/24 connects to Pi 192.168.10.1/24 through existing
Ethernet. The OVS switch ovs-ot owns 172.30.88.1/24 and connects eight
container veth endpoints. Modbus listens on individual IPs at port 5020.
MQTT publishers reach the Pi at 192.168.10.1:1883. No OT host port NAT.

The existing private experiment Docker network 172.30.89.0/24 remains
unchanged. Only its console is published on Debian loopback :8080.
The scoped forwarding rules are a minimum lab containment boundary,
not the secure scenario. See [OVS lifecycle](../ovs/README.md).
