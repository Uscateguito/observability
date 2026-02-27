"""Main entry point for the sensor publisher."""

import json
import os
import signal
import sys
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

from logging_config import configure_logging
from sensors import SensorType, generate_reading

# Configuration from environment
MQTT_BROKER = os.getenv("MQTT_BROKER", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
PUBLISH_INTERVAL = float(os.getenv("PUBLISH_INTERVAL", "2"))
ANOMALY_RATE = float(os.getenv("ANOMALY_RATE", "0.25"))

# Global flag for graceful shutdown
running = True


def signal_handler(signum: int, frame) -> None:
    """Handle shutdown signals gracefully."""
    global running
    running = False


def on_connect(client: mqtt.Client, userdata, flags, reason_code, properties) -> None:
    """Callback when connected to MQTT broker."""
    log = userdata["log"]
    if reason_code == 0:
        log.info("mqtt_connected", broker=MQTT_BROKER, port=MQTT_PORT)
    else:
        log.error("mqtt_connection_failed", reason_code=str(reason_code))


def on_disconnect(client: mqtt.Client, userdata, disconnect_flags, reason_code, properties) -> None:
    """Callback when disconnected from MQTT broker."""
    log = userdata["log"]
    log.warning("mqtt_disconnected", reason_code=str(reason_code))


def publish_sensor_data(client: mqtt.Client, log) -> None:
    """Generate and publish data for all sensors."""
    for sensor_type in SensorType:
        reading = generate_reading(sensor_type, ANOMALY_RATE)

        payload = {
            "sensor": reading.sensor_type.value,
            "value": reading.value,
            "unit": reading.unit,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        topic = f"sensors/{reading.sensor_type.value}"
        client.publish(topic, json.dumps(payload), qos=1)

        log.info(
            "sensor_data_published",
            sensor=reading.sensor_type.value,
            value=reading.value,
            unit=reading.unit,
            is_anomaly=reading.is_anomaly,
            topic=topic,
        )


def main() -> None:
    """Main entry point."""
    log = configure_logging()

    log.info(
        "publisher_starting",
        broker=MQTT_BROKER,
        port=MQTT_PORT,
        interval=PUBLISH_INTERVAL,
        anomaly_rate=ANOMALY_RATE,
    )

    # Set up signal handlers
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)

    # Create MQTT client
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id="sensor-publisher",
    )
    client.user_data_set({"log": log})
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect

    try:
        client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
        client.loop_start()

        while running:
            publish_sensor_data(client, log)
            time.sleep(PUBLISH_INTERVAL)

    except KeyboardInterrupt:
        log.info("publisher_interrupted")
    except Exception as e:
        log.error("publisher_error", error=str(e), error_type=type(e).__name__)
        sys.exit(1)
    finally:
        client.loop_stop()
        client.disconnect()
        log.info("publisher_stopped")


if __name__ == "__main__":
    main()
