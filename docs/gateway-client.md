# Raspberry Pi gateway client

The Debian VM controls a separately checked-out gateway repository on the Pi.
It does not copy files to /opt, install Ansible on Debian for gateway actions,
or implicitly pull code on the Pi. Local simulation commands are unchanged.

First verify the Pi host key and establish SSH access. The client enforces
StrictHostKeyChecking=yes. Run an interactive SSH connection once and verify
the fingerprint out of band before accepting it. The default OT target is
yhwach@192.168.10.1; the checkout is ~/iiot-lab-gateway. Set GATEWAY_USER,
GATEWAY_HOST, GATEWAY_REPO if different. Use SSH keys; no secrets are committed.

```bash
./lab.sh gateway base verify
./lab.sh gateway ovs verify
./lab.sh gateway app verify
./lab.sh gateway app up
./lab.sh gateway app logs
./lab.sh gateway app down
```

For initial network setup or teardown use the Pi's actual Wi-Fi IP (example
192.168.0.62, may change with DHCP). Debian must be able to reach it; otherwise
use the Pi console. The Pi verifies the SSH return path via wlan0 before
mutating eth0.

```bash
GATEWAY_HOST=192.168.0.62 ./lab.sh gateway base up
GATEWAY_HOST=192.168.0.62 ./lab.sh gateway ovs up
GATEWAY_HOST=192.168.0.62 ./lab.sh gateway app up
# Reverse order to shut down:
GATEWAY_HOST=192.168.0.62 ./lab.sh gateway app down
GATEWAY_HOST=192.168.0.62 ./lab.sh gateway ovs down --confirm-network-down
GATEWAY_HOST=192.168.0.62 ./lab.sh gateway base down --confirm-network-down
```

Set GATEWAY_ASK_BECOME_PASS=1 when Ansible needs interactive sudo.
The Pi must already have ansible-core, NetworkManager, Docker and Compose.
See the gateway repository's docs/pi-local.md for migration from the old
deployment and details about the manual eth0 profile and empty OVS bridge.
