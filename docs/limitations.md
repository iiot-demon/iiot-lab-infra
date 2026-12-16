# Scope and limitations

- OVS baseline requires rootful Docker, its iptables backend, systemd,
  dedicated Ethernet IP and IPv4 forwarding. No physical NIC migration.
- Flat, unauthenticated Modbus and MQTT; run only in a controlled lab.
- Root-owned reconciliation is periodic, not instantaneous. Container
  recreation or reboot may interrupt traffic. OVS/host failure affects
  local control; this is not a safety-certified process.
- Experiment management remains Docker-managed; it is not hardened
  separation. The private token is accessible to privileged Docker users.
- Image uses a source-specific tag rather than immutable digest.
- QoS 0 messages may be lost during outages. Camera simulates analytics,
  not video. Process physics are educational.
- Secure scenario is planned only: no VLAN trunk, DMZ, IDS, TLS or
  centralized authentication implementation.
- CI tests a disposable external client/broker and local control outage;
  physical Raspberry Pi / Debian link still requires live verification.
