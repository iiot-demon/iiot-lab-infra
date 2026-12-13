# Network responsibilities

- Docker container topology and the `172.30.88.0/24` OT bridge are defined in `simulation/compose.yaml`.
- This folder documents **host / virtual Ethernet** connectivity beyond Docker. Do not duplicate Compose networks here.
- The existing uploaded OT lab used Docker bridge IPs, which are NOT routed automatically to the Raspberry Pi. An explicit host-published Modbus mapping solves the Scenario 1 access problem.
- The gateway's Wi-Fi AP, MQTT listener, firewall, IDS and VLAN routing belong in `iiot-lab-gateway`.
- Do not silently rewrite the Debian host's routes or the Pi's interfaces from this repository.

See `insecure/README.md` and `secure/README.md`.
