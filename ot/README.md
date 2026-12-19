# OT services on VXLAN (insecure baseline)

Use these local Ansible playbooks instead of the legacy routed deployment.
It assumes Debian and Pi already have their underlay (192.168.10.2/24 and
192.168.10.1/24), with OVS br-sim and vxlan0 (VNI 100) on both sides.
Neither physical NIC is an OVS port. The OT subnet stays 172.30.88.0/24
to preserve the existing device/collector contract. The management Docker
network remains separate (172.30.89.0/24) for the plant and experiment API.
There is no IP forwarding or NAT required on Debian for OT connectivity.

## Prerequisites
- Docker Engine and Compose, OVS, Python 3, iproute2 and nsenter.
- Run as the normal Docker user with `-K`. OT resolves the same local Unix
  socket selected by that user's Docker context/environment, including rootless
  Docker. An explicit `ot_docker_host=unix:///run/user/1000/docker.sock` inventory
  override is supported (use your actual UID). Remote Docker is not supported.
  Compose/image commands run as the user for rootless Docker; host OVS and PID
  namespace attachment still require root. The daemon must already be running.
  No Docker daemon is started or switched automatically.
- Ansible Core and a trusted local checkout: the playbooks execute the endpoint helper with become.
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
- No .env file or SIM_TOKEN is required. Set local deployment values in
  ot/host.ini. The simulation API is unauthenticated; keep the console bound
  to 127.0.0.1 and management interfaces on the private Docker bridge.
  Do not expose this lab management plane to untrusted networks.
- First startup builds a local image from a pinned device source revision on
  GitHub; GitHub and Python package registry connectivity are required.

## Usage

    cd ot
    ansible-playbook -i host.ini playbooks/up.yaml -K
    ansible-playbook -i host.ini playbooks/verify.yaml -K
    ansible-playbook -i host.ini playbooks/attach-device.yaml -K -e ot_service=temperature
    ansible-playbook -i host.ini playbooks/verify-device.yaml -K -e ot_service=temperature
    ansible-playbook -i host.ini playbooks/down.yaml -K

The up playbook starts Compose using the existing files plus the VXLAN override,
then attaches and verifies all eight operational endpoints. The operational
startup gate waits for ot0 with a connected OT route and no IPv4 default route.
The management console and plant retain their Docker management interfaces;
the process-controller starts with network_mode: none. This is deliberate:
removing all Docker networking would break the experiment management plane.

The device inventory remains networking/ovs/topology.json. All veth
interfaces use MTU 1450 (IPv4 underlay MTU 1500), static IPs and stable MACs.
Set bridge_name, tunnel_name and ot_mtu in host.ini to override defaults.
The playbooks manage only device ports, never create/delete the bridge or
tunnel or modify physical interfaces. down removes Compose containers and
owned ports but leaves underlay and overlay intact.

If a container restarts or is recreated, run the up playbook again or use attach-device.yaml; Docker does not preserve the externally added
interface across recreation. There is no background reconciler in this
workflow. Stop a service before using detach-device.yaml with -e ot_service=SERVICE.

## End-to-end verification
verify.yaml checks configuration, not reachability. From the Pi after assigning
its overlay IP, test ping to 172.30.88.20 and TCP port 5020 (e.g.
nc -vz 172.30.88.20 5020). Check the gateway collector logs and MQTT messages
on the broker. If no traffic arrives, inspect UDP 4789 on the underlay.
The Docker management bridge is not a hardened isolation boundary.
