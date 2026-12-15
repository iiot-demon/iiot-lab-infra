# Scenario 1 deployment

## Prerequisites
- Existing Debian VM, Docker Engine, Compose v2 and Python 3; reachable via Ansible.
- Pi broker listening on its isolated Ethernet IP (default 192.168.10.1:1883).
- Existing device image accessible from GHCR (source-specific tag in versions.yml).
- No overlapping Docker/VPN routes for 172.30.88.0/24 or 172.30.89.0/24.
- No competing device sandbox occupying ports 15020/15021/15030/15031 or 8080.

## Ansible configuration

In ansible/group_vars/ot_simulation.yml, preserve your existing settings and add/update these as appropriate:

```yaml
ot_bind_ip: '192.168.10.3'
ot_mqtt_host: '192.168.10.1'
ot_mqtt_port: 1883
sim_management_port: 8080
```

These addresses follow the existing gateway documentation; verify them on your machines. Default Modbus bind is still loopback until explicitly configured.

```bash
./lab.sh preflight
./lab.sh deploy insecure
./lab.sh verify insecure
```

The existing Compose project is upgraded with --remove-orphans; stopping it first is optional. A legacy project named iiot-ot-lab must be stopped manually without volume deletion before deploying. Deploy creates the private token once (simulation/.sim-token, mode 0600) on the Debian target and renders simulation/.env, also mode 0600. Repeated deployments preserve the token. To rotate it, stop the stack, remove only .sim-token on Debian, and redeploy.

Access the console from Arch:

```bash
ssh -N -L 8080:127.0.0.1:8080 vboxuser@192.168.10.3
```

Open http://127.0.0.1:8080 and enter the token shown by running on Debian:

```bash
cat ~/iiot-project/iiot-lab-infra/simulation/.sim-token
```

Adjust the path if ot_deploy_root differs. Do not copy the token into chat or public logs.

## Manual Compose (alternative to Ansible)

From simulation/ copy .env.example to .env only if not already managed by Ansible.
Set the real isolated OT bind IP and Pi broker address, and replace SIM_TOKEN with a cryptographically random value (python3 -c 'import secrets; print(secrets.token_hex(32))'). Protect .env with chmod 600. Then:

```bash
docker compose -f compose.yaml -f compose.insecure.yaml pull
docker compose -f compose.yaml -f compose.insecure.yaml up -d --remove-orphans
docker compose -f compose.yaml -f compose.insecure.yaml ps
```

Do not run two deployments simultaneously.

## Verification

verify insecure checks ten services, read-only Modbus, console HTTP, rejection of unauthenticated ground truth, authenticated truth for all seven devices and two advancing fresh MQTT samples per new publisher via the actual Pi broker. Run with all devices in normal mode. Missing broker, frozen/offline telemetry or wrong clocks fail full verification. For an intentional broker outage use ./lab.sh verify insecure -e ot_verify_mqtt=false; this does not certify MQTT.

No playbook injects a fault, installs OS packages, or changes routes/firewalls.
Shutdown: ./lab.sh down (preserves local token and volumes).
