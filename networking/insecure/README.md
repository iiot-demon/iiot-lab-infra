# Scenario 1 — flat/permissive lab network

The existing dedicated Ethernet link connects Debian (documented 192.168.10.3) to Pi (192.168.10.1); verify actual addresses. Docker operational bridge 172.30.88.0/24 stays flat. Four Modbus ports are published on the configured Debian OT address; the Pi polls them. Camera, environment and energy connect outward to the Pi broker at TCP 1883 through Docker NAT. No new host MQTT listener is created.

A second Docker bridge 172.30.89.0/24 connects experiment-only device HTTP, plant physics and management console; no VLAN tagging or hardened zone boundary. Only the console is host-published, on 127.0.0.1:8080. Device control HTTP is not host-published.

Do not use the home/public LAN as a target for tests. No host route or firewall rewrites are done by this repository.
