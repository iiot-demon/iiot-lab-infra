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

## Process control and physics

- The plant reads actual actuator state via private HTTP and changes temperature/level through an **internal, container-only** HTTP endpoint (`POST /value` on port 8000). Do not publish HTTP port 8000 to the host.
- The Python process controller sets heater ON below 45 °C and OFF above 50 °C, valve ON below 30% and OFF above 70%; at low water level the heater is inhibited. This is an example, not a safety-certified control program.

## Pi/cloud responsibilities

- The existing Pi collector reads the four published host ports; no register or port changes are required.
- The Android phone connects by **Wi-Fi** to the Pi hotspot and sends accelerometer UDP to the Pi (not to this Debian Compose stack).
- Mosquitto and Node-RED are intentionally absent from this Compose file; these live in the gateway and cloud repositories.

## New MQTT endpoints

The three publishers connect to the existing Pi broker (OT_MQTT_HOST / OT_MQTT_PORT, default 192.168.10.1:1883). Topics:

- factory/ot/camera/camera-01
- factory/ot/environment/environment-01
- factory/ot/energy/energy-01

Payload contracts are in iiot-lab-devices/contracts/iot-telemetry.md. They do not expose ground-truth fault labels. The gateway forwarder already subscribes to factory/ot/#; cloud-side detection and dashboards for new payloads are not implemented here.

## Experiment management

Loopback port 8080 (configurable), bearer token; device HTTP bound only to management addresses 172.30.89.x. No direct device HTTP host port mapping. The token must not be sent over an untrusted network; use SSH forwarding. See the device repository management contract.
