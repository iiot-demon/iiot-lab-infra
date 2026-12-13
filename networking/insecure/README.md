# Scenario 1 — flat/permissive lab network

Assume an existing **isolated Ethernet link** between the Debian VM and the Raspberry Pi. A VM NIC can use bridge/host-only routing, but setting up the VM is intentionally outside this repository.

1. Configure Debian's isolated OT interface, e.g. `192.168.50.10/24` (illustrative only).
2. Configure Raspberry Pi OT interface, e.g. `192.168.50.2/24` in `iiot-lab-gateway`.
3. Set `ot_bind_ip` to Debian's actual isolated OT address.
4. Compose publishes the four device ports on that interface: 15020/15021/15030/15031.
5. The Pi's collector must use `DEBIAN_OT_IP:15020` etc. It **cannot** use Docker service names or direct `172.30.88.x` IPs from outside that Docker network.

This is intentionally insecure: plaintext Modbus and no protocol-level authentication. Keep the link separate from the internet and any household/campus network. No routing or blanket firewall disabling is required.
