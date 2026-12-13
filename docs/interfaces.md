# Interface contract (from uploaded OT source)

## Internal Docker ports and names

| Device | Docker DNS | Internal Modbus | Read/write | Host port (insecure) |
|---|---|---:|---|---:|
| Temperature | `temperature` | 5020 | FC04 input register 0, signed int16 / 100 °C | 15020 |
| Level | `level` | 5020 | FC04 input register 0, signed int16 / 100 % | 15021 |
| Heater | `heater` | 5020 | FC01 read / FC05 write coil 0 | 15030 |
| Valve | `valve` | 5020 | FC01 read / FC05 write coil 0 | 15031 |

Modbus Unit ID = 1 (as used in the original Python device clients).

**Warning:** host ports **15030 and 15031 permit state-changing Modbus requests** in the insecure lab. Tests here are read-only; only run the lab on a disconnected/isolated network.

## PLC and physics

- OpenPLC Editor/runtime API: `https://127.0.0.1:8443` on Debian; not a Modbus endpoint.
- The plant reads actuator coils and changes temperature/level through an **internal, container-only** HTTP endpoint (`POST /value` on port 8000). Do not publish HTTP port 8000 to the host.
- The optional demo controller sets heater ON below 45 °C and OFF above 50 °C, valve ON below 30% and OFF above 70%; at low water level the heater is inhibited. This is an example, not a safety-certified control program.

## Pi/cloud responsibilities

- `iiot-lab-gateway` maps the four host port numbers to Modbus polling. The current uploaded `mqtt_publisher.py` expects Docker DNS and port 5020; it **must be adapted** for these external host/port mappings before moving it to the Pi.
- The Android phone connects by **Wi-Fi** to the Pi hotspot and sends accelerometer UDP to the Pi (not to this Debian Compose stack).
- Mosquitto and Node-RED are intentionally absent from this Compose file; these live in the gateway and cloud repositories.
