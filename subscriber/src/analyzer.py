"""Sensor data analysis with range validation."""

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum


class AnalysisStatus(str, Enum):
    VALID = "valid"
    INVALID = "invalid"


@dataclass
class SensorRange:
    """Valid range for a sensor type."""

    min_value: float
    max_value: float
    unit: str


# Valid ranges for each sensor type
SENSOR_RANGES: dict[str, SensorRange] = {
    "temperature": SensorRange(min_value=-20.0, max_value=50.0, unit="°C"),
    "humidity": SensorRange(min_value=0.0, max_value=100.0, unit="%"),
    "power": SensorRange(min_value=0.0, max_value=10.0, unit="kW"),
}


@dataclass
class AnalysisResult:
    """Result of analyzing a sensor reading."""

    sensor: str
    value: float
    unit: str
    status: AnalysisStatus
    min_valid: float
    max_valid: float
    analyzed_at: str
    original_timestamp: str
    reason: str | None = None


def analyze_reading(sensor: str, value: float, unit: str, timestamp: str) -> AnalysisResult:
    """Analyze a sensor reading and determine if it's within valid range."""
    sensor_range = SENSOR_RANGES.get(sensor)

    if sensor_range is None:
        return AnalysisResult(
            sensor=sensor,
            value=value,
            unit=unit,
            status=AnalysisStatus.INVALID,
            min_valid=0,
            max_valid=0,
            analyzed_at=datetime.now(timezone.utc).isoformat(),
            original_timestamp=timestamp,
            reason=f"Unknown sensor type: {sensor}",
        )

    is_valid = sensor_range.min_value <= value <= sensor_range.max_value

    reason = None
    if not is_valid:
        if value < sensor_range.min_value:
            reason = f"Value {value} below minimum {sensor_range.min_value}"
        else:
            reason = f"Value {value} above maximum {sensor_range.max_value}"

    return AnalysisResult(
        sensor=sensor,
        value=value,
        unit=unit,
        status=AnalysisStatus.VALID if is_valid else AnalysisStatus.INVALID,
        min_valid=sensor_range.min_value,
        max_valid=sensor_range.max_value,
        analyzed_at=datetime.now(timezone.utc).isoformat(),
        original_timestamp=timestamp,
        reason=reason,
    )
