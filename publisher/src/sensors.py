"""Sensor data generation with configurable anomaly rate."""

import random
from dataclasses import dataclass
from enum import Enum


class SensorType(str, Enum):
    TEMPERATURE = "temperature"
    HUMIDITY = "humidity"
    POWER = "power"



@dataclass
class SensorConfig:
    """Configuration for a sensor type."""

    sensor_type: SensorType
    min_valid: float
    max_valid: float
    unit: str
    # Range for anomalous values (outside valid range)
    anomaly_low: float
    anomaly_high: float


SENSOR_CONFIGS: dict[SensorType, SensorConfig] = {
    SensorType.TEMPERATURE: SensorConfig(
        sensor_type=SensorType.TEMPERATURE,
        min_valid=-20.0,
        max_valid=50.0,
        unit="°C",
        anomaly_low=-40.0,
        anomaly_high=80.0,
    ),
    SensorType.HUMIDITY: SensorConfig(
        sensor_type=SensorType.HUMIDITY,
        min_valid=0.0,
        max_valid=100.0,
        unit="%",
        anomaly_low=-10.0,
        anomaly_high=120.0,
    ),
    SensorType.POWER: SensorConfig(
        sensor_type=SensorType.POWER,
        min_valid=0.0,
        max_valid=10.0,
        unit="kW",
        anomaly_low=-2.0,
        anomaly_high=15.0,
    ),
}


@dataclass
class SensorReading:
    """A single sensor reading."""

    sensor_type: SensorType
    value: float
    unit: str
    is_anomaly: bool


def generate_reading(sensor_type: SensorType, anomaly_rate: float = 0.25) -> SensorReading:
    """Generate a sensor reading with configurable anomaly probability."""
    config = SENSOR_CONFIGS[sensor_type]
    is_anomaly = random.random() < anomaly_rate

    if is_anomaly:
        # Generate value outside valid range
        if random.random() < 0.5:
            # Below minimum
            value = random.uniform(config.anomaly_low, config.min_valid - 0.1)
        else:
            # Above maximum
            value = random.uniform(config.max_valid + 0.1, config.anomaly_high)
    else:
        # Generate valid value
        value = random.uniform(config.min_valid, config.max_valid)

    return SensorReading(
        sensor_type=sensor_type,
        value=round(value, 2),
        unit=config.unit,
        is_anomaly=is_anomaly,
    )
