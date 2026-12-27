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
import rootless

BRIDGE = os.environ.get("OT_OVS_BRIDGE", "br-sim")
TUNNEL = os.environ.get("OT_OVS_TUNNEL", "vxlan0")
MTU = int(os.environ.get("OT_MTU", "1450"))


SECURE = os.environ.get("IIOT_S2_VLAN") == "1"
ROOTLESS = os.environ.get("IIOT_ROOTLESS_DOCKER") == "1"


def topology():
    t = m.topology(ROOT / "networking" / "ovs" / "topology.json")
    t["bridge"] = BRIDGE
    if SECURE:
        for name, spec in t["devices"].items():
            suffix = int(spec["ip"].split(".")[-1].split("/")[0])
            vlan = 20 if name == "process-controller" else 30 if suffix >= 50 else 10
            subnet = 88 if vlan == 10 else vlan
            spec.update(vlan=vlan, ip=f"172.30.{subnet}.{suffix}/24", ofport=1000+suffix,
                        route="172.30.20.40/32" if vlan == 10 else "172.30.88.0/24",
                        via=f"172.30.{subnet}.1")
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
    owner = m.value("Port", TUNNEL, "external_ids")
    if SECURE:
        if (m.value("Port", TUNNEL, "vlan_mode") != "trunk" or
                m.value("Port", TUNNEL, "trunks") != "[10, 20, 30]" or
                "iiot_s2" not in owner or MTU != 1446):
            raise RuntimeError("Run Scenario 2 debian-up.yaml before attaching devices")
        m.out("systemctl", "is-active", "--quiet", "iiot-s2-links.service")
    elif "iiot_s2" in owner:
        raise RuntimeError("Remove Scenario 2 VLANs before using the flat simulation")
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
    if SECURE:
        if (m.value("Port", port, "tag") != str(spec["vlan"]) or
                m.value("Port", port, "vlan_mode") != "access" or
                m.value("Port", port, "protected") != "true" or
                m.value("Port", port, "trunks") != "[]" or
                int(m.value("Interface", port, "ofport")) != spec["ofport"]):
            raise RuntimeError(f"Incorrect Scenario 2 access port: {port}")
        routes = json.loads(m.ns(pid, "ip", "-4", "-j", "route", "show", "exact", spec["route"]))
        if len(routes) != 1 or routes[0].get("gateway") != spec["via"] or routes[0].get("dev") != "ot0":
            return False
    elif m.value("Port", port, "tag") != "[]" or m.value("Port", port, "trunks") != "[]":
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
        options = [f"external_ids:{m.TAG}={m.OWNER}"]
        if SECURE:
            options += ["vlan_mode=access", f"tag={spec['vlan']}", "protected=true",
                        "--", "set", "Interface", port, f"ofport_request={spec['ofport']}"]
        m.ovs("add-port", BRIDGE, port, "--", "set", "Port", port, *options)
        if SECURE and int(m.value("Interface", port, "ofport")) != spec["ofport"]:
            raise RuntimeError(f"Reserved OpenFlow port unavailable for {name}")
        m.out("ip", "link", "set", port, "up")
        m.ns(pid, "ip", "link", "set", "ot0", "up")
        if SECURE:
            m.ns(pid, "ip", "route", "add", spec["route"], "via", spec["via"], "dev", "ot0")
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
        config = rootless.load_config(os.environ.get("DOCKER_HOST")) if ROOTLESS else None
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
            if config:
                rootless.validate_container(pid, config)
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
