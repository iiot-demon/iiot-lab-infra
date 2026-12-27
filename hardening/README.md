# Workload hardening


## Scenario 2 container hardening

Container deployment is included in the existing secure lifecycle. To run it
directly, use the same local user/daemon and private PKI bundle as the secure
launcher. Prepare network and PKI first. Requires Ansible Core, Docker Compose
v2, and the same existing workload dependencies. Use Debian/Pi cgroup v2.


On Debian, in the infra checkout, run as the existing Docker user. Both OT
and cloud use the selected local Docker context. Ansible elevates host OVS
and monitoring tasks only.

    env IIOT_PKI_DIR="$HOME/.local/share/iiot-pki/infra" IIOT_DEVICES_REPO="/absolute/path/to/iiot-lab-devices" ansible-playbook -i localhost, -c local hardening/playbooks/containers-up.yaml -K
    env IIOT_PKI_DIR="$HOME/.local/share/iiot-pki/infra" IIOT_DEVICES_REPO="/absolute/path/to/iiot-lab-devices" ansible-playbook -i localhost, -c local hardening/playbooks/containers-verify.yaml -K

The ten simulation services run as distinct named UIDs 21001–21010 inside the
device image. OVS attaches network namespaces from the host, so the applications
do not require NET_ADMIN or NET_RAW. No host login accounts are created. Secure OT containers do not restart
automatically because their transient OVS attachments and the rootless
management namespace policy must be restored by the launcher.


Every long-running secure container drops all Linux capabilities, uses
no-new-privileges, a read-only root filesystem, a bounded noexec /tmp and
bounded Docker logs. Docker's default seccomp and (where supported)
docker-default AppArmor profiles remain in force. The verifier checks actual
PID 1 security flags and cgroup v2 limits, in addition to Compose and Docker
inspect. No new custom seccomp/AppArmor profiles, privileged application
containers or Docker socket mounts are required. Broker and Node-RED data
volumes remain writable as required by those services.

The source PKI bundle remains private and unchanged. Ansible makes copies
under its private .container-runtime directory, with per-service paths and
0400 files owned by that service's container UID. It uses a short-lived,
networkless Python helper with only CHOWN and DAC_OVERRIDE for correct UID
translation under either rootful or rootless Docker. No keys are passed in
environment variables or exposed to other workloads. Changed credential
generations recreate their consumers. Stop the secure stack before removing
or replacing the bundle; the down command preserves named volumes and PKI.
Do not recursively chmod/chown the bundle to make startup work.


The up playbook also installs the root-owned iiot-ot-containers.timer.
Every two minutes it checks the expected containers, configured runtime policy,
and whether they are running, restarting, OOM-killed or unhealthy. Failures are
reported to the host journal with IIOT_CONTAINER_POLICY. This is lightweight
detection; no automatic kill or restart action is performed by the monitor.
Use:

    sudo journalctl -u iiot-ot-containers.service -n 50 --no-pager
    sudo systemctl start iiot-ot-containers.service

The secure lifecycle down stops the timer after stopping containers. If taking
the stack down manually, disable the timer first. Never mount the Docker socket
in an application container. The periodic monitor is host-side only.

