#!/usr/bin/env python3
"""Root-owned OVS lifecycle for the fixed, flat Scenario 1 topology."""
import argparse
import fcntl
import ipaddress
import json
import os
from pathlib import Path
import subprocess
import sys

OWNER = "iiot-lab-infra"
TAG = "iiot-owner"
ALIAS = "iiot-lab-infra:"
CHAIN = "IIOT_OVS"
CONFIG = Path(__file__).with_name("topology.json")


def run(*args, check=True):
    result = subprocess.run(args, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=30)
    if check and result.returncode:
        raise RuntimeError(f"{' '.join(args)}: {result.stderr.strip()}")
    return result


def out(*args):
    return run(*args).stdout.strip()


def ovs(*args, check=True):
    return run("ovs-vsctl", "--timeout=5", *args, check=check)


def value(table, name, key):
    return ovs("get", table, name, key).stdout.strip().strip('"')


def ipjson(*args):
    return json.loads(out("ip", "-j", *args))


def link(name, pid=None):
    cmd = ["ip", "-j", "link", "show", "dev", name]
    if pid is not None:
        cmd = ["nsenter", "-t", str(pid), "-n", "--", *cmd]
    result = run(*cmd, check=False)
    return json.loads(result.stdout)[0] if not result.returncode else None


def ns(pid, *args):
    return out("nsenter", "-t", str(pid), "-n", "--", *args)


def log(level, message):
    print(f"[{level}] {message}", flush=True)


def topology(path):
    t = json.loads(Path(path).read_text())
    if (t["project"], t["bridge"], t["gateway"], t["transit"]) != (
            "iiot-ot-simulation", "ovs-ot", "172.30.88.1/24", "192.168.10.0/24"):
        raise ValueError("Only the fixed insecure baseline is implemented")
    expected = {"temperature", "level", "heater", "valve", "process-controller",
                "camera", "environment", "energy"}
    if set(t["devices"]) != expected:
        raise ValueError("Invalid device inventory")
    ips, macs, ports = set(), set(), set()
    for spec in t["devices"].values():
        import re
        addr = ipaddress.ip_interface(spec["ip"])
        if addr.network != ipaddress.ip_network("172.30.88.0/24") or addr.ip in (
                addr.network.network_address, addr.network.broadcast_address,
                ipaddress.ip_address("172.30.88.1")):
            raise ValueError("Invalid device address")
        if not re.fullmatch(r"02:[0-9a-f]{2}(:[0-9a-f]{2}){4}", spec["mac"]):
            raise ValueError("Expected locally administered MAC")
        if not re.fullmatch(r"iiot-ot[0-9]{1,3}", spec["port"]):
            raise ValueError("Invalid lab port name")
        ips.add(addr.ip); macs.add(spec["mac"]); ports.add(spec["port"])
    if any(len(s) != len(expected) for s in (ips, macs, ports)):
        raise ValueError("Duplicate device IP, MAC or port")
    return t


def bridge_present(t):
    return ovs("br-exists", t["bridge"], check=False).returncode == 0


def bridge_owned(t):
    return value("Bridge", t["bridge"], f"external_ids:{TAG}") == OWNER


def port_owned(port):
    return value("Port", port, f"external_ids:{TAG}") == OWNER


def project_containers(t, running=False):
    args = ["docker", "ps"]
    if not running:
        args.append("-a")
    ids = out(*args, "--filter", f"label=com.docker.compose.project={t['project']}", "-q").splitlines()
    if not ids:
        return {}
    containers = json.loads(out("docker", "inspect", *ids))
    result = {}
    for c in containers:
        service = c["Config"]["Labels"].get("com.docker.compose.service")
        if service not in t["devices"]:
            continue
        if service in result:
            raise RuntimeError(f"Multiple containers for {service}; replicas are unsupported")
        result[service] = c
    return result


def running_pid(c):
    return c["State"]["Pid"] if c["State"]["Running"] else 0


def transit_iface(t):
    matches = [item["ifname"] for item in ipjson("-4", "addr", "show")
               if any(a.get("local") == "192.168.10.3" and a.get("prefixlen") == 24
                      for a in item.get("addr_info", []))]
    if len(matches) != 1:
        raise RuntimeError("Expected exactly one Debian OT transit interface 192.168.10.3/24")
    route = ipjson("-4", "route", "get", "192.168.10.1")[0]
    if route.get("dev") != matches[0] or route.get("gateway"):
        raise RuntimeError("Pi not directly reachable on OT transit")
    return matches[0]


def forwarding_rules(t):
    iface = transit_iface(t)
    br = t["bridge"]
    # Allow only the lab's intended inter-host flows, before Docker's default
    # FORWARD DROP. No policy changes, no global flush, no NAT.
    return [
        ["-i", iface, "-o", br, "-s", t["transit"], "-d", "172.30.88.0/24",
         "-m", "conntrack", "--ctstate", "ESTABLISHED,RELATED", "-j", "ACCEPT"],
        ["-i", br, "-o", iface, "-s", "172.30.88.0/24", "-d", t["transit"],
         "-m", "conntrack", "--ctstate", "ESTABLISHED,RELATED", "-j", "ACCEPT"],
        ["-i", iface, "-o", br, "-s", t["transit"], "-d", "172.30.88.0/24",
         "-p", "tcp", "--dport", "5020", "-j", "ACCEPT"],
        ["-i", br, "-o", iface, "-s", "172.30.88.0/24", "-d", "192.168.10.1/32",
         "-p", "tcp", "--dport", "1883", "-j", "ACCEPT"],
    ]


def ipt(*args, check=True):
    return run("iptables", "-w", "5", *args, check=check)


def guard_ok():
    result = run("nft", "list", "table", "inet", "iiot_ot_guard", check=False)
    if result.returncode or "ovs-ot" not in result.stdout or "drop" not in result.stdout:
        raise RuntimeError("Missing OVS nftables exposure guard; run networking up")


def forward(t, repair):
    guard_ok()
    if out("sysctl", "-n", "net.ipv4.ip_forward") != "1":
        raise RuntimeError("IPv4 forwarding disabled")
    if ipt("-S", "DOCKER-USER", check=False).returncode:
        raise RuntimeError("Docker iptables backend with DOCKER-USER is required")
    rules = forwarding_rules(t)
    exists = ipt("-S", CHAIN, check=False).returncode == 0
    jump = ["-m", "comment", "--comment", OWNER, "-j", CHAIN]
    if not exists:
        if not repair:
            raise RuntimeError("Missing lab forwarding chain")
        ipt("-N", CHAIN)
    current = ipt("-S", CHAIN).stdout.splitlines()
    # Chain is exclusively reserved for this lab; refuse unknown content.
    expected = len(rules)
    matches = all(ipt("-C", CHAIN, *r, check=False).returncode == 0 for r in rules)
    if not matches or len([r for r in current if r.startswith("-A ")]) != expected:
        if not repair:
            raise RuntimeError("Lab forwarding rules missing or inconsistent")
        if len(current) > 1:
            raise RuntimeError("Existing lab chain has unexpected rules; inspect before repair")
        for rule in rules:
            ipt("-A", CHAIN, *rule)
        log("CHANGED", "Installed scoped OT forwarding rules")
    if ipt("-C", "DOCKER-USER", *jump, check=False).returncode:
        if not repair:
            raise RuntimeError("Missing lab forwarding jump")
        ipt("-I", "DOCKER-USER", "1", *jump)
        log("CHANGED", "Installed lab forwarding jump")


def ensure_bridge(t, repair):
    br = t["bridge"]
    if not bridge_present(t):
        if not repair:
            raise RuntimeError("OVS bridge missing")
        if link(br):
            raise RuntimeError("Unowned kernel interface collision")
        for route in ipjson("-4", "route", "show"):
            dst = route.get("dst", "default")
            if dst != "default" and ipaddress.ip_network(dst, strict=False).overlaps(
                    ipaddress.ip_network("172.30.88.0/24")):
                raise RuntimeError(f"Conflicting OT route {route}")
        ovs("add-br", br, "--", "set", "Bridge", br,
            f"external_ids:{TAG}={OWNER}", "fail_mode=standalone")
        log("CHANGED", f"Created {br}")
    if not bridge_owned(t):
        raise RuntimeError("Refusing to manage unowned bridge")
    if value("Bridge", br, "fail_mode") != "standalone":
        raise RuntimeError("Unexpected bridge fail mode")
    allowed = {spec["port"] for spec in t["devices"].values()}
    for port in ovs("list-ports", br).stdout.splitlines():
        if port not in allowed or not port_owned(port):
            raise RuntimeError(f"Unexpected or unowned bridge port {port}")
    addresses = {f"{a['local']}/{a['prefixlen']}" for item in ipjson("-4", "addr", "show", "dev", br)
                 for a in item.get("addr_info", [])}
    if addresses - {t["gateway"]}:
        raise RuntimeError(f"Unexpected bridge addresses: {addresses}")
    if t["gateway"] not in addresses:
        if not repair:
            raise RuntimeError("Bridge gateway address missing")
        out("ip", "addr", "add", t["gateway"], "dev", br)
        log("CHANGED", "Assigned OVS gateway IP")
    if "UP" not in link(br)["flags"]:
        if not repair:
            raise RuntimeError("Bridge administratively down")
        out("ip", "link", "set", br, "up")
        log("CHANGED", "Enabled OVS bridge")
    log("PASS", f"{br} {t['gateway']}")


def attached(t, spec, pid):
    port = spec["port"]
    host, peer = link(port), link("ot0", pid)
    if not host or not peer:
        return False
    if host.get("ifalias") != ALIAS + port or peer.get("ifalias") != ALIAS + port:
        return False
    if host.get("link_index") != peer["ifindex"] or peer.get("link_index") != host["ifindex"]:
        return False
    if peer.get("address") != spec["mac"] or "UP" not in peer["flags"] or "UP" not in host["flags"]:
        return False
    bridge = ovs("port-to-br", port, check=False)
    if bridge.returncode or bridge.stdout.strip() != t["bridge"] or not port_owned(port):
        return False
    addresses = json.loads(ns(pid, "ip", "-4", "-j", "addr", "show", "dev", "ot0"))
    if {f"{a['local']}/{a['prefixlen']}" for i in addresses for a in i["addr_info"]} != {spec["ip"]}:
        return False
    routes = json.loads(ns(pid, "ip", "-4", "-j", "route", "show", "exact", t["transit"]))
    if len(routes) != 1 or routes[0].get("dev") != "ot0" or routes[0].get("gateway") != "172.30.88.1":
        return False
    if json.loads(ns(pid, "ip", "-4", "-j", "route", "show", "default")):
        return False
    if value("Port", port, "tag") != "[]" or value("Port", port, "trunks") != "[]":
        raise RuntimeError(f"Unexpected VLAN configuration on {port}")
    return int(value("Interface", port, "ofport")) > 0


def detach(t, spec):
    port = spec["port"]
    host = link(port)
    bridge = ovs("port-to-br", port, check=False)
    if bridge.returncode == 0:
        if bridge.stdout.strip() != t["bridge"] or not port_owned(port):
            raise RuntimeError(f"Refusing unowned OVS port {port}")
        if host and host.get("ifalias") != ALIAS + port:
            raise RuntimeError(f"Refusing unowned link {port}")
        ovs("del-port", t["bridge"], port)
    if host:
        if host.get("ifalias") != ALIAS + port:
            raise RuntimeError(f"Refusing unowned link {port}")
        out("ip", "link", "del", port)
    if host or bridge.returncode == 0:
        log("CHANGED", f"Detached {port}")


def attach(t, name, spec, pid):
    if attached(t, spec, pid):
        log("PASS", f"{name}: {spec['ip']} {spec['mac']}")
        return
    port = spec["port"]
    detach(t, spec)
    if link("ot0", pid):
        raise RuntimeError(f"{name}: unexpected ot0; refusing overwrite")
    peer = port + "p"
    if link(peer):
        raise RuntimeError(f"Peer name collision: {peer}")
    out("ip", "link", "add", port, "type", "veth", "peer", "name", peer)
    try:
        out("ip", "link", "set", port, "alias", ALIAS + port)
        out("ip", "link", "set", peer, "netns", str(pid))
        ns(pid, "ip", "link", "set", peer, "name", "ot0")
        ns(pid, "ip", "link", "set", "ot0", "alias", ALIAS + port)
        ns(pid, "ip", "link", "set", "ot0", "address", spec["mac"])
        ns(pid, "ip", "addr", "add", spec["ip"], "dev", "ot0")
        ns(pid, "ip", "link", "set", "ot0", "up")
        ns(pid, "ip", "route", "replace", t["transit"], "via", "172.30.88.1", "dev", "ot0")
        # No default IPv4 route on operational workloads: Docker management
        # DNS and directly connected experiment traffic still work.
        for route in json.loads(ns(pid, "ip", "-4", "-j", "route", "show", "default")):
            ns(pid, "ip", "-4", "route", "del", "default", "dev", route["dev"])
        ovs("add-port", t["bridge"], port, "--", "set", "Port", port,
            f"external_ids:{TAG}={OWNER}")
        out("ip", "link", "set", port, "up")
        if not attached(t, spec, pid):
            raise RuntimeError(f"{name}: attachment did not converge")
        log("CHANGED", f"{name}: attached {spec['ip']} {spec['mac']}")
    except Exception:
        # The host link was created by this invocation; deleting removes its peer.
        ovs("--if-exists", "del-port", t["bridge"], port, check=False)
        run("ip", "link", "del", port, check=False)
        raise


def devices(t, repair, require_all=False):
    containers = project_containers(t)
    errors = []
    for name, spec in t["devices"].items():
        try:
            pid = running_pid(containers[name]) if name in containers else 0
            if not pid:
                if repair:
                    detach(t, spec)
                if require_all:
                    raise RuntimeError("container not running")
                continue
            if repair:
                attach(t, name, spec, pid)
            elif not attached(t, spec, pid):
                raise RuntimeError("OVS port, address, MAC or route is inconsistent")
            else:
                log("PASS", f"{name}: {spec['ip']} {spec['mac']}")
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as error:
            log("FAIL", f"{name}: {error}")
            errors.append(name)
    if errors:
        raise RuntimeError("Device attachment failures: " + ", ".join(errors))


def down(t):
    if project_containers(t, running=True):
        raise RuntimeError("Stop simulation containers before OVS teardown")
    if bridge_present(t):
        if not bridge_owned(t):
            raise RuntimeError("Refusing unowned bridge")
        allowed = {s["port"] for s in t["devices"].values()}
        for port in ovs("list-ports", t["bridge"]).stdout.splitlines():
            if port not in allowed or not port_owned(port):
                raise RuntimeError(f"Refusing teardown: unknown port {port}")
        for spec in t["devices"].values():
            detach(t, spec)
        ovs("del-br", t["bridge"])
        log("CHANGED", "Deleted lab OVS bridge")
    jump = ["-m", "comment", "--comment", OWNER, "-j", CHAIN]
    if ipt("-S", CHAIN, check=False).returncode == 0:
        rules = forwarding_rules(t)
        current = ipt("-S", CHAIN).stdout.splitlines()
        if len([r for r in current if r.startswith("-A ")]) != len(rules) or not all(
                ipt("-C", CHAIN, *r, check=False).returncode == 0 for r in rules):
            raise RuntimeError("Unexpected lab chain content; refusing firewall teardown")
        while ipt("-C", "DOCKER-USER", *jump, check=False).returncode == 0:
            ipt("-D", "DOCKER-USER", *jump)
        ipt("-F", CHAIN)
        ipt("-X", CHAIN)
        log("CHANGED", "Removed lab forwarding rules")
    log("PASS", "OVS teardown complete; nftables containment and packages retained")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["up", "reconcile", "verify", "verify-devices", "down"])
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("--confirm-network-down", action="store_true")
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise RuntimeError("Run as root")
    t = topology(args.config)
    with open("/run/lock/iiot-ovs.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.action == "down":
            if not args.confirm_network_down:
                raise RuntimeError("Explicit teardown confirmation required")
            down(t)
            return
        repair = args.action in ("up", "reconcile")
        forward(t, repair)
        ensure_bridge(t, repair)
        devices(t, repair, require_all=args.action == "verify-devices")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as error:
        log("FAIL", str(error))
        sys.exit(1)
