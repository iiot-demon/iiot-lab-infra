# Deployment guide

## Prerequisites (not managed here)

- Arch Ansible controller can SSH to the Debian VM.
- Debian VM already has Docker Engine, Docker Compose v2 plugin, Python 3 and a network route from Pi to Debian's isolated OT interface.
- Working outbound access to GHCR to pull `ghcr.io/iiot-demon/iiot-lab-devices:main` (or a cached image and a pinned local override). If GHCR package is private, authenticate Docker.
- Ensure `172.30.88.0/24` does not collide with existing host or VPN networks.

## Setup

1. Copy `ansible/inventory.example.ini` to `ansible/inventory.ini` and edit the Debian SSH host.
2. Copy `ansible/group_vars/ot_simulation.example.yml` to `ansible/group_vars/ot_simulation.yml` and set `ot_bind_ip` to the actual dedicated OT Ethernet interface address, or leave `127.0.0.1` for local tests.
3. Check `versions.yml` for the published device image and set `ot_deploy_root` to your actual checkout, currently `~/iiot-project/iiot-lab-infra`. No local device source tree is required.
4. Stop the original `iiot-ot-lab` Compose project manually (without `-v`) if it is still running; the new deployment refuses to compete with it for API/OT resources.
5. From Arch run `./lab.sh preflight`, `./lab.sh deploy insecure`, then `./lab.sh verify insecure`.
6. From Raspberry Pi, separately validate connectivity to `<OT_BIND_IP>:15020`, `15021`, `15030`, `15031` and update its Modbus collector to read these distinct ports.

To run Compose manually from the Debian VM instead of Ansible:

```bash
cd ~/iiot-project/iiot-lab-infra/simulation
cp .env.example .env
# edit OT_BIND_IP, SIMULATED_DEVICE_IMAGE; do not use a public network bind IP
# start stand-in controller until OpenPLC is configured:
docker compose --profile demo -f compose.yaml -f compose.insecure.yaml pull
docker compose --profile demo -f compose.yaml -f compose.insecure.yaml up -d
docker compose --profile demo -f compose.yaml -f compose.insecure.yaml ps
```

When OpenPLC's v4 Modbus master and ST program are configured and running, stop the demo controller before proceeding (`docker compose --profile demo stop demo-controller`) and set `ot_controller: openplc` for subsequent deployments.

**Network/SSH safety:** none of these playbooks install packages, rewrite host interfaces, flush firewall rules or touch the Raspberry Pi. Actual IPs must be verified outside this repo before setting a non-loopback bind address.

## Test output

`./lab.sh verify insecure` checks running service names and reads each Modbus endpoint through the published host port using Python standard-library sockets (FC04/FC01 only). All tests are **read-only**. Repeat from the Pi with `python3 tests/test_modbus.py --host <OT_BIND_IP>` once the networking is connected.

## Shutdown

`./lab.sh down` stops the Compose stack without deleting persistent PLC data. No `down -v` is used.
