# OVS operational networking

Scenario 1 uses a flat standalone OVS bridge named ovs-ot. The Debian
host owns 172.30.88.1/24 on the internal bridge interface. Eight lab
containers have veth pairs, static OT IPs and locally administered MACs
from topology.json. The Pi route via 192.168.10.3 is unchanged.

manager.py is installed root-owned under /usr/local/lib/iiot-ovs.
It validates ownership, serializes operations with flock and refuses
unknown ports or conflicting addresses. The systemd timer reconciles
running container attachments every 5 seconds and restores them after
container recreation or host reboot. Short communication interruptions
during restarts are expected. No physical NIC is moved or reconfigured.

Do not run the manager as root from an untrusted checkout. Use Ansible
to install the root-owned copy. For debugging:
  sudo ovs-vsctl show
  sudo ovs-ofctl dump-ports ovs-ot
  sudo journalctl -u iiot-ovs-reconcile.service -n 100
  sudo python3 /usr/local/lib/iiot-ovs/manager.py verify-devices

The private Docker management bridge remains. The OVS link provides the
explicit route to the Pi subnet. Operational containers have no IPv4
default route, and their startup gate waits for the OVS route before
starting application code. Docker management aliases remain available
inside the separate directly connected bridge. It is not a hardened isolation boundary.
