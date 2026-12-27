#!/usr/bin/env python3
"""Resolve a local Docker daemon and manage the lab bridge inside RootlessKit.

Host root is needed only for Linux/OVS network operations, never to run the
rootless application daemon. A daemon's child namespace is validated before
entering it; no global firewall is changed by this helper.
"""
import json
import fcntl
import os
from pathlib import Path
import stat
import socket
import struct
import subprocess
import sys
import tempfile

CONFIG = Path("/etc/iiot-s2-rootless.json")
RULES = Path("/etc/iiot-s2-rootless.nft")
SNAPSHOT = Path("/run/iiot-s2-rootless.snapshot")
BRIDGE = "br-iiot-mgmt"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(args, **kwargs):
    return subprocess.check_output(args, text=True, **kwargs).strip()


def socket_info(uri):
    require(uri.startswith("unix:///") and not any(x in uri for x in "\n\r,"),
            "A local Unix Docker endpoint is required")
    p = Path(uri.removeprefix("unix://"))
    require(p.is_absolute() and p.exists() and stat.S_ISSOCK(p.stat().st_mode),
            f"Docker socket unavailable: {p}")
    return p


def docker(uri, *args):
    env = dict(os.environ)
    env.pop("DOCKER_CONTEXT", None)
    env.pop("DOCKER_HOST", None)
    return run(["docker", "--host", uri, *args], env=env)


def discover():
    # DOCKER_CONTEXT takes precedence over DOCKER_HOST; keep the caller's daemon.
    uri = os.environ.get("DOCKER_HOST") if not os.environ.get("DOCKER_CONTEXT") else None
    if not uri:
        uri = run(["docker", "context", "inspect", run(["docker", "context", "show"]),
                   "--format", "{{.Endpoints.docker.Host}}"])
    p = socket_info(uri)
    sec = json.loads(docker(uri, "info", "--format", "{{json .SecurityOptions}}"))
    rootless = any("name=rootless" in opt for opt in sec)
    uid = p.stat().st_uid if rootless else 0
    if rootless:
        require(uid != 0 and os.geteuid() in (uid, 0), "Select your own rootless Docker daemon")
    return {"socket": uri, "rootless": rootless, "uid": uid}


def load_config(uri=None):
    s = CONFIG.lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_uid == 0 and not s.st_mode & 0o022,
            "Untrusted rootless policy config")
    config = json.loads(CONFIG.read_text())
    require(config.get("rootless") is True and config["uid"] > 0,
            "Invalid rootless policy config")
    require(uri is None or config["socket"] == uri,
            "Selected Docker daemon differs from Scenario 2 network; rerun network setup")
    return config


def namespace(config):
    uri, uid = config["socket"], config["uid"]
    p = socket_info(uri)
    require(p.stat().st_uid == uid, "Rootless Docker socket owner changed")
    sec = json.loads(docker(uri, "info", "--format", "{{json .SecurityOptions}}"))
    require(any("name=rootless" in opt for opt in sec), "Expected rootless Docker daemon")
    # Use Linux's authenticated Unix-socket peer PID. RootlessKit versions
    # differ in their state directory and detached-netns layout, so the
    # actual Docker listener (dockerd) is a more reliable anchor than a
    # RootlessKit child_pid file. The kernel reports host-mapped credentials.
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(5)
        conn.connect(str(p))
        pid, peer_uid, _ = struct.unpack("3i", conn.getsockopt(socket.SOL_SOCKET,
                                          socket.SO_PEERCRED, struct.calcsize("3i")))
    require(pid > 1 and peer_uid == uid, "Docker socket peer has unexpected host credentials")
    proc = Path("/proc") / str(pid)
    require(proc.stat().st_uid == uid, "Docker daemon process has wrong owner")
    rows = (proc / "uid_map").read_text().splitlines()
    require([int(v) for v in rows[0].split()] == [0, uid, 1],
            "RootlessKit child is outside the expected user namespace")
    require((proc / "ns/user").stat().st_ino != Path("/proc/self/ns/user").stat().st_ino,
            "Rootless Docker must have a separate user namespace")
    network = proc / "ns/net"
    if network.stat().st_ino == Path("/proc/self/ns/net").stat().st_ino:
        # Docker 29+ may run dockerd in the host network namespace while
        # RootlessKit keeps the bridge namespace in a detached nsfs mount.
        # The daemon reports its own RootlessKit state directory via /version.
        components = json.loads(docker(uri, "version", "--format", "{{json .Server.Components}}"))
        kit = next((c for c in components if c["Name"].lower() == "rootlesskit"), {})
        state_dir = Path(kit.get("Details", {}).get("StateDir", ""))
        require(state_dir.is_absolute(), "RootlessKit did not report its detached netns directory")
        network = proc / "root" / str(state_dir).lstrip("/") / "netns"
        if not network.exists():
            child_file = state_dir / "child_pid"
            st = child_file.lstat()
            require(stat.S_ISREG(st.st_mode) and st.st_uid == uid, "Unsafe RootlessKit child_pid")
            child = Path("/proc") / str(int(child_file.read_text().strip()))
            require((child / "ns/user").stat().st_ino == (proc / "ns/user").stat().st_ino,
                    "Unexpected RootlessKit child user namespace")
            network = child / "root" / str(state_dir).lstrip("/") / "netns"
    return proc, network


def nsrun(target, *args):
    # Hold the network namespace fd; validate its owning user namespace
    # (Linux NS_GET_USERNS ioctl) before using host tools in it.
    proc, network = target
    fd = os.open(network, os.O_RDONLY)
    try:
        require(os.fstat(fd).st_ino != Path("/proc/self/ns/net").stat().st_ino,
                "Refusing host namespace")
        owner = fcntl.ioctl(fd, 0xB701)
        try:
            require(os.fstat(owner).st_ino == (proc / "ns/user").stat().st_ino,
                    "Network namespace not owned by the selected Docker user namespace")
        finally:
            os.close(owner)
        return run(["nsenter", f"--net=/proc/self/fd/{fd}", "--", *args], pass_fds=(fd,))
    finally:
        os.close(fd)


def state(proc):
    return "\n".join(nsrun(proc, "/usr/sbin/nft", "-s", "list", "table", family, table)
                     for family, table in (("inet", "iiot_s2_mgmt"), ("bridge", "iiot_s2_l2")))


def bridge(proc):
    data = json.loads(nsrun(proc, "/usr/sbin/ip", "-d", "-j", "link", "show", "dev", BRIDGE))
    require(data[0]["linkinfo"]["info_kind"] == "bridge", "Management interface is not a bridge")
    return data[0]["linkinfo"]["info_data"]


def apply(config):
    proc = namespace(config)
    bridge(proc)
    nsrun(proc, "/usr/sbin/ip", "link", "set", "dev", BRIDGE, "type", "bridge",
          "vlan_default_pvid", "50", "vlan_filtering", "1")
    nsrun(proc, "/usr/sbin/nft", "-f", str(RULES))
    fd, tmp = tempfile.mkstemp(dir=SNAPSHOT.parent)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(state(proc) + "\n")
        os.replace(tmp, SNAPSHOT)
    finally:
        Path(tmp).unlink(missing_ok=True)
    verify(config)


def verify(config):
    proc = namespace(config)
    info = bridge(proc)
    require(int(info["vlan_filtering"]) == 1 and int(info["vlan_default_pvid"]) == 50,
            "Rootless management bridge VLAN filtering is missing")
    require(SNAPSHOT.is_file() and SNAPSHOT.read_text().strip() == state(proc),
            "Rootless management network firewall drift; restart iiot-s2-links.service")
    print("Rootless management VLAN 50 and namespace firewall verified")


def remove(config):
    proc = namespace(config)
    # This is the daemon's namespace only; do not modify any other tables.
    for family, table in (("inet", "iiot_s2_mgmt"), ("bridge", "iiot_s2_l2")):
        if f"table {family} {table}" in nsrun(proc, "/usr/sbin/nft", "list", "tables").splitlines():
            nsrun(proc, "/usr/sbin/nft", "delete", "table", family, table)
    SNAPSHOT.unlink(missing_ok=True)


def validate_container(pid, config):
    parent, network = namespace(config)
    proc = Path("/proc") / str(pid)
    require((proc / "ns/user").stat().st_ino == (parent / "ns/user").stat().st_ino,
            "Docker PID is not in the selected daemon's user namespace")
    target = (proc / "ns/net").stat().st_ino
    require(target not in (network.stat().st_ino,
                           Path("/proc/self/ns/net").stat().st_ino),
            "Refusing to attach an OT port to a shared network namespace")


def main():
    op = sys.argv[1]
    if op == "discover":
        print(json.dumps(discover()))
    else:
        require(os.geteuid() == 0, "Host network operations require sudo")
        config = load_config(sys.argv[2] if len(sys.argv) > 2 else None)
        {"apply": apply, "verify": verify, "remove": remove}[op](config)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyError) as exc:
        print(f"Rootless network check: {exc}", file=sys.stderr)
        sys.exit(1)
