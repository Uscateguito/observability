"""Main entry point for the sensor subscriber."""

import json
import os
import signal
import sys
from dataclasses import asdict

import paho.mqtt.client as mqtt
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure

from analyzer import AnalysisStatus, analyze_reading
from logging_config import configure_logging

# Configuration from environment
MQTT_BROKER = os.getenv("MQTT_BROKER", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "sensors")

# Topics to subscribe
TOPICS = [
    ("sensors/temperature", 1),
    ("sensors/humidity", 1),
    ("sensors/power", 1),
]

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
        # Subscribe to all sensor topics
        client.subscribe(TOPICS)
        log.info("mqtt_subscribed", topics=[t[0] for t in TOPICS])
    else:
        log.error("mqtt_connection_failed", reason_code=str(reason_code))


def on_disconnect(client: mqtt.Client, userdata, disconnect_flags, reason_code, properties) -> None:
    """Callback when disconnected from MQTT broker."""
    log = userdata["log"]
    log.warning("mqtt_disconnected", reason_code=str(reason_code))


def on_message(client: mqtt.Client, userdata, msg: mqtt.MQTTMessage) -> None:
    """Callback when a message is received."""
    log = userdata["log"]
    collection = userdata["collection"]

    try:
        payload = json.loads(msg.payload.decode())

        log.info(
            "sensor_data_received",
            topic=msg.topic,
            sensor=payload.get("sensor"),
            value=payload.get("value"),
        )

        # Analyze the reading
        result = analyze_reading(
            sensor=payload["sensor"],
            value=payload["value"],
            unit=payload["unit"],
            timestamp=payload["timestamp"],
        )

        # Log the analysis result
        if result.status == AnalysisStatus.VALID:
            log.info(
                "sensor_analysis_valid",
                sensor=result.sensor,
                value=result.value,
                min_valid=result.min_valid,
                max_valid=result.max_valid,
            )
        else:
            log.warning(
                "sensor_analysis_invalid",
                sensor=result.sensor,
                value=result.value,
                reason=result.reason,
                min_valid=result.min_valid,
                max_valid=result.max_valid,
            )

        # Store in MongoDB
        document = asdict(result)
        document["status"] = result.status.value  # Convert enum to string
        collection.insert_one(document)

        log.info(
            "analysis_stored",
            sensor=result.sensor,
            status=result.status.value,
        )

    except json.JSONDecodeError as e:
        log.error("invalid_json_payload", error=str(e), topic=msg.topic)
    except KeyError as e:
        log.error("missing_field_in_payload", field=str(e), topic=msg.topic)
    except Exception as e:
        log.error("message_processing_error", error=str(e), error_type=type(e).__name__)


def main() -> None:
    """Main entry point."""
    log = configure_logging()

    log.info(
        "subscriber_starting",
        mqtt_broker=MQTT_BROKER,
        mqtt_port=MQTT_PORT,
        mongo_uri=MONGO_URI,
        mongo_db=MONGO_DB,
    )

    # Set up signal handlers
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)

    # Connect to MongoDB
    try:
        mongo_client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        mongo_client.admin.command("ping")
        db = mongo_client[MONGO_DB]
        collection = db["analyses"]
        log.info("mongodb_connected", uri=MONGO_URI, database=MONGO_DB)
    except ConnectionFailure as e:
        log.error("mongodb_connection_failed", error=str(e))
        sys.exit(1)

    # Create MQTT client
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id="sensor-subscriber",
    )
    client.user_data_set({"log": log, "collection": collection})
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message

    try:
        client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
        client.loop_forever()

    except KeyboardInterrupt:
        log.info("subscriber_interrupted")
    except Exception as e:
        log.error("subscriber_error", error=str(e), error_type=type(e).__name__)
        sys.exit(1)
    finally:
        client.disconnect()
        mongo_client.close()
        log.info("subscriber_stopped")


if __name__ == "__main__":
    main()
