#!/usr/bin/env python3
"""Attach the existing OT device inventory to an externally managed VXLAN bridge."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "networking" / "ovs"))
import manager as m

BRIDGE = os.environ.get("OT_OVS_BRIDGE", "br-sim")
TUNNEL = os.environ.get("OT_OVS_TUNNEL", "vxlan0")
MTU = int(os.environ.get("OT_MTU", "1450"))


def topology():
    t = m.topology(ROOT / "networking" / "ovs" / "topology.json")
    t["bridge"] = BRIDGE
    return t


def validate_overlay(t):
    if m.run("systemctl", "is-active", "--quiet", "iiot-ovs-reconcile.timer", check=False).returncode == 0:
        raise RuntimeError("Legacy OVS reconciliation timer is active; stop it before using VXLAN")
    if not m.bridge_present(t):
        raise RuntimeError(f"Missing OVS bridge {BRIDGE}; deploy ovs-host first")
    if m.ovs("port-to-br", TUNNEL).stdout.strip() != BRIDGE:
        raise RuntimeError(f"Tunnel {TUNNEL} is not attached to {BRIDGE}")
    if m.value("Interface", TUNNEL, "type") != "vxlan":
        raise RuntimeError("Expected VXLAN interface")
    if int(m.value("Interface", TUNNEL, "ofport")) <= 0:
        raise RuntimeError("VXLAN interface has no operational OpenFlow port")
    if not 576 <= MTU <= 1450:
        raise ValueError("Expected OT_MTU between 576 and 1450 for a 1500-byte IPv4 underlay")


def attached(t, spec, pid):
    port = spec["port"]
    host, peer = m.link(port), m.link("ot0", pid)
    if not host or not peer:
        return False
    if host.get("ifalias") != m.ALIAS + port or peer.get("ifalias") != m.ALIAS + port:
        return False
    if host.get("link_index") != peer["ifindex"] or peer.get("link_index") != host["ifindex"]:
        return False
    if peer.get("address") != spec["mac"]:
        return False
    if any("UP" not in x["flags"] or x["mtu"] != MTU for x in (host, peer)):
        return False
    bridge = m.ovs("port-to-br", port, check=False)
    if bridge.returncode or bridge.stdout.strip() != BRIDGE or not m.port_owned(port):
        return False
    if m.value("Port", port, "tag") != "[]" or m.value("Port", port, "trunks") != "[]":
        raise RuntimeError(f"Unexpected VLAN configuration on {port}")
    addresses = json.loads(m.ns(pid, "ip", "-4", "-j", "addr", "show", "dev", "ot0"))
    if {f"{a['local']}/{a['prefixlen']}" for i in addresses for a in i["addr_info"]} != {spec["ip"]}:
        return False
    if json.loads(m.ns(pid, "ip", "-4", "-j", "route", "show", "default")):
        return False
    if json.loads(m.ns(pid, "ip", "-4", "-j", "route", "show", "exact", t["transit"])):
        return False
    return int(m.value("Interface", port, "ofport")) > 0


def attach(t, name, spec, pid):
    if attached(t, spec, pid):
        m.log("PASS", f"{name}: {spec['ip']}")
        return
    port = spec["port"]
    m.detach(t, spec)
    if m.link("ot0", pid):
        raise RuntimeError(f"{name}: unexpected ot0; refusing overwrite")
    peer = port + "p"
    if m.link(peer):
        raise RuntimeError(f"Peer name collision: {peer}")
    m.out("ip", "link", "add", port, "type", "veth", "peer", "name", peer)
    try:
        m.out("ip", "link", "set", port, "alias", m.ALIAS + port)
        m.out("ip", "link", "set", port, "mtu", str(MTU))
        m.out("ip", "link", "set", peer, "netns", str(pid))
        m.ns(pid, "ip", "link", "set", peer, "name", "ot0")
        m.ns(pid, "ip", "link", "set", "ot0", "alias", m.ALIAS + port)
        m.ns(pid, "ip", "link", "set", "ot0", "address", spec["mac"])
        m.ns(pid, "ip", "link", "set", "ot0", "mtu", str(MTU))
        m.ns(pid, "ip", "addr", "add", spec["ip"], "dev", "ot0")
        # No default IPv4 route or route to the physical underlay.
        for route in json.loads(m.ns(pid, "ip", "-4", "-j", "route", "show", "default")):
            m.ns(pid, "ip", "-4", "route", "del", "default", "dev", route["dev"])
        m.ovs("add-port", BRIDGE, port, "--", "set", "Port", port,
              f"external_ids:{m.TAG}={m.OWNER}")
        m.out("ip", "link", "set", port, "up")
        m.ns(pid, "ip", "link", "set", "ot0", "up")
        if not attached(t, spec, pid):
            raise RuntimeError(f"{name}: attachment did not converge")
        m.log("CHANGED", f"{name}: {spec['ip']} attached to {BRIDGE}")
    except Exception:
        m.ovs("--if-exists", "del-port", BRIDGE, port, check=False)
        m.run("ip", "link", "del", port, check=False)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["attach", "verify", "detach", "preflight", "preflight-down"])
    parser.add_argument("service", nargs="?")
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise RuntimeError("Run as root")
    t = topology()
    if args.service and args.service not in t["devices"]:
        raise ValueError(f"Unknown OT service {args.service}")
    with open("/run/lock/iiot-ovs.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.action not in ("detach", "preflight-down"):
            validate_overlay(t)
        elif m.run("systemctl", "is-active", "--quiet", "iiot-ovs-reconcile.timer", check=False).returncode == 0:
            raise RuntimeError("Stop legacy OVS timer first")
        containers = m.project_containers(t)
        if args.action in ("preflight", "preflight-down"):
            for name, container in containers.items():
                if "OT_LINK_MODE=vxlan" not in container["Config"].get("Env", []):
                    raise RuntimeError(f"{name}: legacy container exists; stop and remove the old simulation first")
            return
        names = [args.service] if args.service else list(t["devices"])
        for name in names:
            spec = t["devices"][name]
            container = containers.get(name)
            pid = m.running_pid(container) if container else 0
            if args.action == "detach":
                if pid:
                    raise RuntimeError(f"Stop {name} before detaching its port")
                m.detach(t, spec)
                continue
            if not pid:
                raise RuntimeError(f"{name}: container not running")
            if "OT_LINK_MODE=vxlan" not in container["Config"].get("Env", []):
                raise RuntimeError(f"{name}: not started with the VXLAN Compose override")
            if args.action == "attach":
                attach(t, name, spec, pid)
            elif not attached(t, spec, pid):
                raise RuntimeError(f"{name}: attachment differs from inventory")
            else:
                m.log("PASS", f"{name}: {spec['ip']}")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as error:
        m.log("FAIL", str(error))
        sys.exit(1)
