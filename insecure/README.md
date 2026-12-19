# Scenario 1 — complete Debian OT infrastructure

From the Debian checkout:

```bash
ansible-galaxy collection install -r requirements.yml
cd insecure
ansible-playbook up.yaml -K
```

This imports the existing Debian Ethernet, both OVS overlays and segmentation
guard, overlay verification, and OT simulation deployment/attachment.
It reads the three existing inventories, rejects inconsistent shared settings,
and does not invoke the legacy routed lifecycle. OT endpoints can start before
the Pi MQTT broker comes online; the top-level project launcher verifies live
telemetry after all hosts are ready.

Configure the physical interface in both debian-host/host.ini and
ovs-host/inventory.ini before first use. Stop any competing legacy deployment.
The OT playbook selects the invoking user's local Docker socket (rootless or
rootful), while OVS attachments remain privileged. It retains the pinned local
image build-if-missing behavior and does not migrate daemon data or images.
No automatic rollback is performed after a failed stage.
