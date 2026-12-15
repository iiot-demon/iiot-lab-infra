# Architecture — Scenario 1

```text
Debian VM (192.168.10.3 illustrative)
  OT bridge 172.30.88.0/24
    temperature .20, level .21, heater .30, valve .31
    process-controller (autonomous Modbus feedback)
    camera .50, environment .51, energy .52
     |                           |
     | host-published Modbus     | MQTT TCP 1883 outbound
     | 15020/15021/15030/15031    |
     +----------- physical Ethernet -----------+
                                               v
                               Raspberry Pi 192.168.10.1
                               collector -> existing broker
                               phone UDP -> existing broker
                               optional cloud forwarder -> cloud

  Experiment management bridge 172.30.89.0/24
    device HTTP :8000 via *-mgmt aliases (specific bind addresses)
    plant .40 -> actual actuator state / sensor physics
    management -> token-protected fault injection and ground truth
      -> Debian loopback :8080 (SSH tunnel for remote browser)
```

The seven device endpoints have two interfaces. The controller is only on OT; the plant and console are only on the experiment network. The experiment network models researcher access to the simulated physical world, not a factory security zone. No ground-truth fault labels are intentionally sent to MQTT. Management separation is a simulation convenience, not hardened isolation or an IEC 62443 security claim. Both are Docker bridge networks; outbound connections use Docker host routing/NAT.

The Pi broker remains the sole operational edge broker; no local production broker, Node-RED or cloud is deployed here. Existing Modbus port mappings and controller logic are unchanged. The secure overlay remains a placeholder.
