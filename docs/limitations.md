# Scope, implementation status and limitations

- This repository configures no Debian packages, VM resources, VirtualBox NICs, physical switches, Pi Wi-Fi AP or cloud services.
- Scenario 1 pulls the Python simulation image published by `iiot-lab-devices` on GHCR. Availability depends on a successful image build and package visibility/access. The `main` tag is mutable; pin a digest for reproducible experiments.
- Static code validation does not establish that the real Debian VM, network routes, Modbus master, or Raspberry Pi are functioning.
- OpenPLC v4 needs an independently configured Modbus master plugin and matching ST program; demo-controller is a substitute, not proof of deployed PLC automation.
- Scenario 2 is a documented target, not a currently enforced DMZ/VLAN/IDS deployment.
- No redundancy, A/B OTA update, or automatic OS rollback is implemented. Gateway/cloud failure must not stop autonomous PLC control, but monitoring can be interrupted.
- Insecure services are intended only for a dedicated isolated lab. Do not connect this demonstration to a production OT network.
