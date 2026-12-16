# Scenario 1 — routed OT network

Dedicated Ethernet: Debian 192.168.10.3/24, Pi 192.168.10.1/24.
Docker operational bridge br-iiot-ot (172.30.88.0/24) uses routed IPv4.
The Pi has a persistent route via Debian. Temperature .20, level .21,
heater .30 and valve .31 listen on TCP 5020; no host NAT or host ports.
The controller .40, camera .50, environment .51 and energy .52 have stable
OT addresses. MQTT publishers reach the Pi at 192.168.10.1:1883.

Debian deployment installs a separate nftables guard limiting routed OT
traffic to the dedicated Ethernet interface and OT bridge. This is a lab
exposure boundary, not a hardened OT segmentation policy. The private
management bridge 172.30.89.0/24 and loopback console :8080 remain unchanged.
See docs/deployment.md for prerequisites and migration. No public exposure.
