#!/usr/bin/env python3
"""Read-only Modbus TCP checks for the four exported OT simulation devices.

No third-party packages are required. No register or coil writes are performed.
Use from Debian or any host with a route to 172.30.88.0/24.
"""

import argparse
import json
import socket
import struct
import sys

ENDPOINTS = {
    "temperature": ("172.30.88.20", 5020, 4),
    "level": ("172.30.88.21", 5020, 4),
    "heater": ("172.30.88.30", 5020, 1),
    "valve": ("172.30.88.31", 5020, 1),
}


def receive_exact(sock: socket.socket, size: int) -> bytes:
    data = b""
    while len(data) < size:
        piece = sock.recv(size - len(data))
        if not piece:
            raise ConnectionError("connection closed before complete Modbus response")
        data += piece
    return data


def read_modbus(host: str, port: int, fc: int, timeout: float) -> int:
    # MBAP [transaction 2, protocol 2, length 2, unit 1] + PDU [fc, address, count]
    pdu = struct.pack(">BHH", fc, 0, 1)
    request = struct.pack(">HHHB", 1, 0, len(pdu) + 1, 1) + pdu
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(request)
        mbap = receive_exact(sock, 7)
        transaction, protocol, length, unit = struct.unpack(">HHHB", mbap)
        if (transaction, protocol, unit) != (1, 0, 1) or length < 3 or length > 260:
            raise ValueError(f"Invalid Modbus MBAP: {mbap!r}")
        response = receive_exact(sock, length - 1)
    if response[0] == (fc | 0x80):
        raise RuntimeError(f"Modbus exception code {response[1]}")
    if response[0] != fc:
        raise ValueError(f"Unexpected Modbus function {response[0]}")
    if fc == 4:
        if len(response) != 4 or response[1] != 2:
            raise ValueError(f"Invalid FC04 response: {response!r}")
        return struct.unpack(">h", response[2:4])[0]
    if fc == 1:
        if len(response) != 3 or response[1] != 1:
            raise ValueError(f"Invalid FC01 response: {response!r}")
        return response[2] & 1
    raise ValueError(f"Unsupported read-only test FC {fc}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only OT Modbus connectivity test")
    parser.add_argument("--timeout", type=float, default=3)
    args = parser.parse_args()
    result = {}
    failures = []
    for name, (host, port, fc) in ENDPOINTS.items():
        try:
            raw = read_modbus(host, port, fc, args.timeout)
            result[name] = {"host": host, "port": port, "function": fc, "value": (raw / 100 if fc == 4 else bool(raw)), "ok": True}
        except (OSError, RuntimeError, ValueError) as exc:
            result[name] = {"host": host, "port": port, "function": fc, "ok": False, "error": str(exc)}
            failures.append(name)
    print(json.dumps({"results": result, "passed": not failures}, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
