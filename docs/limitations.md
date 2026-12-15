# Scope and limitations

- Existing Debian VM, physical link and Pi broker are prerequisites. No host routing, VM creation, Wi-Fi, firewall or cloud changes.
- Scenario 1 is deliberately flat and permissive. Modbus and MQTT are plaintext; keep the lab isolated. No public exposure.
- Separate simulation management plumbing and bearer token protect researcher ground truth from ordinary operation by design; Docker bridges are not hardened security boundaries, and the token is visible to privileged Docker users.
- Published device image uses a source-specific tag (not immutable digest). GHCR access is required.
- Local production runs without cloud or broker, but QoS 0 messages can be lost when disconnected. Full verification requires fresh telemetry and synchronized clocks.
- Camera sends simulated analytics metadata, not video. Physics is educational, not calibrated or safety certified.
- Secure scenario is planned only. No VLAN/DMZ/IDS or centralized authentication is deployed.
- CI tests a disposable broker; it does not prove that the real Debian/Pi link works.
