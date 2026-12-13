"""Exercise the Modbus probe with a local, disposable test server."""
import socket
import struct
import threading
import unittest
from test_modbus import read_modbus


class ProtocolTests(unittest.TestCase):
    def check_request(self, function: int, payload: bytes, expected: int):
        ready = threading.Event()
        listen = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listen.bind(('127.0.0.1', 0))
        listen.listen(1)
        port = listen.getsockname()[1]
        failures = []

        def serve():
            ready.set()
            try:
                conn, _ = listen.accept()
                with conn:
                    request = conn.recv(4096)
                    tx, proto, length, unit = struct.unpack('>HHHB', request[:7])
                    if (tx, proto, length, unit, request[7]) != (1, 0, 6, 1, function):
                        raise AssertionError(f'Bad request header: {request!r}')
                    packet = struct.pack('>HHHB', 1, 0, len(payload) + 1, 1) + payload
                    conn.sendall(packet)
            except BaseException as exc:
                failures.append(exc)
            finally:
                listen.close()

        t = threading.Thread(target=serve, daemon=True)
        t.start()
        ready.wait(timeout=1)
        result = read_modbus('127.0.0.1', port, function, 1)
        t.join(timeout=1)
        self.assertFalse(failures)
        self.assertEqual(expected, result)

    def test_fc04_signed_sensor(self):
        self.check_request(4, bytes([4, 2]) + struct.pack('>h', -123), -123)

    def test_fc01_coil(self):
        self.check_request(1, bytes([1, 1, 1]), 1)


if __name__ == '__main__':
    unittest.main()
