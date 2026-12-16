# Architecture — Scenario 1

```text
Raspberry Pi (192.168.10.1)
  collector -> MQTT broker -> optional cloud forwarder
       |
       | routed Ethernet / 192.168.10.0/24
       |
Debian VM (192.168.10.3)
  Linux IPv4 forwarding + scoped lab guard
       |
  OVS internal interface ovs-ot (172.30.88.1/24)
       |
  flat L2 switch: per-device veth pairs
    temperature .20, level .21, heater .30, valve .31
    process-controller .40 (autonomous control)
    camera .50, environment .51, energy .52
  Private Docker management network 172.30.89.0/24
    seven device HTTP aliases, plant .40, management console
    loopback :8080 (SSH tunnel)
```

The operational network is controlled by OVS, not Docker. Eight containers
receive ot0 interfaces from the root-owned manager; seven also attach to
the private simulation bridge. The controller has only OVS and static
operational name resolution. The operational containers have no default
IPv4 route, only directly connected networks and the dedicated Pi transit.
No physical Ethernet port is attached to OVS in this baseline.

Local process control and plant physics must continue without the Pi,
broker or cloud. OVS and the Debian host remain local dependencies.
The simulation network is a researcher convenience, not a hardened
security zone. Secure VLANs, DMZ and firewall policy remain future work.
