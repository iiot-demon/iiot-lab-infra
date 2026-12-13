# IIoT Lab Infra — architecture

```text
Arch Ansible controller
  |
  | SSH / automation
  v
Debian VM (this repository)
  |-- Docker OT bridge 172.30.88.0/24
  |    |-- OpenPLC runtime v4.3.2 (ST / Modbus master: manual integration)
  |    |-- temperature (Modbus TCP 5020, FC04 register 0)
  |    |-- level       (Modbus TCP 5020, FC04 register 0)
  |    |-- heater      (Modbus TCP 5020, FC01/FC05 coil 0)
  |    |-- valve       (Modbus TCP 5020, FC01/FC05 coil 0)
  |    |-- plant (reads coils, updates sensor values via internal HTTP)
  |    `-- optional demo-controller (must not conflict with OpenPLC)
  |
  `-- isolated OT NIC / host-published Modbus 15020/15021/15030/15031
                       |
                       v
             Raspberry Pi (iiot-lab-gateway)
               Modbus collector -> MQTT broker
               Wi-Fi AP <- Android accelerometer over UDP
                       |
                       v
             Node-RED (iiot-lab-cloud)
             Wazuh Cloud (separate security stream)
```

Control and telemetry are independent. If the gateway/cloud fails, the local plant controller should continue working. The OpenPLC runtime container *starting* does not mean it is controlling the plant: configure the v4 Modbus master plugin and ST mapping first. Until then use the optional demo controller as a clearly labeled stand-in.

The original OT source bundle also included Mosquitto, mqtt-publisher, an Android UDP-to-Modbus service and Node-RED. Those are intentionally removed from this infrastructure's Compose ownership: gateway/cloud repos own them now.
