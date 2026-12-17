# OT services on VXLAN (insecure baseline)

Use this local lifecycle instead of the legacy routed Ansible deployment.
It assumes Debian and Pi already have their underlay (192.168.10.2/24 and
192.168.10.1/24), with OVS br-sim and vxlan0 (VNI 100) on both sides.
Neither physical NIC is an OVS port. The OT subnet stays 172.30.88.0/24
to preserve the existing device/collector contract. The management Docker
network remains separate (172.30.89.0/24) for the plant and experiment API.
There is no IP forwarding or NAT required on Debian for OT connectivity.

## Prerequisites
- Docker Engine and Compose, OVS, Python 3, iproute2 and nsenter.
- A trusted local checkout: endpoint scripts execute Python from it via sudo.
- Stop the legacy simulation using its old deployment workflow and disable
  iiot-ovs-reconcile.timer before migrating. Do not mix the legacy routed
  manager with these scripts; both manage the same Compose project/ports.
  If old OVS-owned ports remain, clean them using the old workflow first.
- Configure the Pi br-sim internal interface with 172.30.88.1/24 and MTU 1450
  (persist separately in the Pi network playbook). Remove the old Pi route
  for 172.30.88.0/24 via 192.168.10.3 if it exists; the subnet is now directly
  connected on br-sim. The Pi broker must
  publish on that overlay IP: set MQTT_BIND_IP=172.30.88.1 in its gateway
  env before recreating the broker. The existing gateway collector uses
  the correct OT device IPs already. Allow UDP 4789 only on the underlay
  between the two endpoints. VXLAN itself has no authentication/encryption.
- Prepare simulation/.env from simulation/.env.example; OT_ENV_FILE can select
  another file. OT_OVERLAY_MQTT_HOST defaults to 172.30.88.1.
  No SIM_TOKEN is needed or accepted by the VXLAN override (old values are ignored).
  The local simulation API is unauthenticated; keep the console bound to
  127.0.0.1 and the device management interfaces on the private Docker bridge.
  Do not expose this lab management plane to untrusted networks.
- First startup builds a local image from a pinned device source revision on
  GitHub; GitHub and Python package registry connectivity are required.

## Usage (from repository root)

    ./ot/up.sh
    ./ot/verify.sh
    ./ot/verify-device.sh temperature
    ./ot/attach-device.sh temperature
    ./ot/down.sh

The up script starts Compose using the existing files plus the VXLAN override,
then attaches and verifies all eight operational endpoints. The operational
startup gate waits for ot0 with a connected OT route and no IPv4 default route.
The management console and plant retain their Docker management interfaces;
the process-controller starts with network_mode: none. This is deliberate:
removing all Docker networking would break the experiment management plane.

The device inventory remains networking/ovs/topology.json. All veth
interfaces use MTU 1450 (IPv4 underlay MTU 1500), static IPs and stable MACs.
OT_OVS_BRIDGE, OT_OVS_TUNNEL and OT_MTU override local defaults.
The scripts manage only device ports, never create/delete the bridge or
tunnel or modify physical interfaces. down removes Compose containers and
owned ports but leaves underlay and overlay intact.

If a container restarts or is recreated, run ./ot/up.sh again or attach
that service manually; Docker does not preserve the externally added
interface across recreation. There is no background reconciler in this
workflow. Stop a service before using ./ot/detach-device.sh SERVICE.

## End-to-end verification
verify.sh checks configuration, not reachability. From the Pi after assigning
its overlay IP, test ping to 172.30.88.20 and TCP port 5020 (e.g.
nc -vz 172.30.88.20 5020). Check the gateway collector logs and MQTT messages
on the broker. If no traffic arrives, inspect UDP 4789 on the underlay.
The Docker management bridge is not a hardened isolation boundary.
