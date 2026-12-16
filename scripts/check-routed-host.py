#!/usr/bin/env python3
"""Read-only validation of the routed Debian host. No configuration mutations."""
import ipaddress
import json
import re
import subprocess
import sys


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def require_version(text, minimum, name):
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", text)
    if not match or tuple(map(int, match.groups())) < minimum:
        raise RuntimeError(f"{name} >= {'.'.join(map(str, minimum))} required; found {text}")


def main():
    address = "192.168.10.3"
    require_version(run("docker", "version", "--format", "{{.Server.Version}}"), (24, 0, 0), "Docker Engine")
    require_version(run("docker", "compose", "version", "--short"), (2, 20, 0), "Docker Compose")
    if "rootless" in run("docker", "info", "--format", "{{json .SecurityOptions}}"):
        raise RuntimeError("Rootful Linux Docker required for OVS attachment")
    if run("sysctl", "-n", "net.ipv4.ip_forward") != "1":
        raise RuntimeError("IPv4 forwarding is disabled; enable intentionally on Debian before deployment")
    interfaces = json.loads(run("ip", "-4", "-j", "addr", "show"))
    matches = [item["ifname"] for item in interfaces if any(
        info.get("local") == address and info.get("prefixlen") == 24
        for info in item.get("addr_info", []))]
    if len(matches) != 1 or not re.fullmatch(r"[a-zA-Z0-9_.-]+", matches[0]):
        raise RuntimeError("Expected one dedicated Debian interface with 192.168.10.3/24")
    iface = matches[0]
    route = json.loads(run("ip", "-4", "-j", "route", "get", "192.168.10.1"))[0]
    if route.get("dev") != iface or route.get("gateway"):
        raise RuntimeError("Pi must be directly reachable through the dedicated OT interface")
    for route in json.loads(run("ip", "-4", "-j", "route", "show")):
        dest = route.get("dst", "default")
        if dest == "default":
            continue
        if ipaddress.ip_network(dest, strict=False).overlaps(ipaddress.ip_network("172.30.88.0/24")):
            if route.get("dev") != "ovs-ot" or dest != "172.30.88.0/24":
                raise RuntimeError(f"Conflicting OT network route: {route}; stop legacy Docker OT simulation or resolve overlap")
    print(iface)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        sys.exit(1)
