"""Read-only subscriber; executed in the camera container using its MQTT config."""
import datetime
import json
import os
import queue
import time
import uuid
import paho.mqtt.client as mqtt

EXPECTED = {
    "factory/ot/camera/camera-01": ("camera", {"person_count", "visibility", "scene_change"}),
    "factory/ot/environment/environment-01": ("environment", {"co2_ppm", "humidity_pct", "ventilation_speed_pct"}),
    "factory/ot/energy/energy-01": ("energy", {"power_kw", "energy_kwh", "inputs_valid"}),
}


def valid_sample(topic, payload, retained, now):
    if retained or topic not in EXPECTED:
        return False
    category, fields = EXPECTED[topic]
    try:
        stamp = datetime.datetime.fromisoformat(payload["timestamp"])
        age = (now - stamp).total_seconds()
        return (payload["schema_version"] == 1
                and payload["category"] == category
                and payload["device_id"] == topic.rsplit("/", 1)[1]
                and bool(payload["boot_id"])
                and type(payload["sequence"]) is int and payload["sequence"] > 0
                and -5 <= age <= 20 and fields <= payload.keys()
                and "mode" not in payload and "actual" not in payload)
    except (ValueError, KeyError, TypeError):
        return False


def main():
    messages = queue.Queue()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                         client_id="infra-verify-" + uuid.uuid4().hex[:12])
    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            client.subscribe([(topic, 0) for topic in EXPECTED])
    def on_message(client, userdata, message):
        try:
            payload = json.loads(message.payload)
            if isinstance(payload, dict):
                messages.put((message.topic, payload, message.retain))
        except (ValueError, TypeError):
            pass
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(os.environ["MQTT_HOST"], int(os.environ.get("MQTT_PORT", "1883")), 30)
    client.loop_start()
    seen = {}
    deadline = time.monotonic() + 25
    try:
        # Two advancing samples per device distinguish a live stream from frozen replay.
        while time.monotonic() < deadline:
            try:
                topic, payload, retained = messages.get(timeout=max(.01, deadline - time.monotonic()))
            except queue.Empty:
                break
            if not valid_sample(topic, payload, retained, datetime.datetime.now(datetime.timezone.utc)):
                continue
            boot, seq = payload["boot_id"], payload["sequence"]
            previous = seen.get(topic)
            count = 1 if not previous or previous[0] != boot else previous[2] + int(seq > previous[1])
            if previous and previous[0] == boot:
                seq = max(seq, previous[1])
            seen[topic] = (boot, seq, count)
            if all(seen.get(t, ("", 0, 0))[2] >= 2 for t in EXPECTED):
                print(json.dumps({t: {"sequence": seen[t][1], "fresh": True} for t in EXPECTED}, indent=2))
                return
        raise RuntimeError("Missing or frozen IoT streams: " + ", ".join(t for t in EXPECTED if seen.get(t, ("", 0, 0))[2] < 2))
    finally:
        client.disconnect()
        client.loop_stop()


if __name__ == "__main__":
    main()
