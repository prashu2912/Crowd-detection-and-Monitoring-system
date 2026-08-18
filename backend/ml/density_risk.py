"""Module 2: Crowd Density & Risk Analysis."""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "zones.json"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class MovementSpeed(str, Enum):
    SLOW = "SLOW"
    NORMAL = "NORMAL"
    FAST = "FAST"


@dataclass
class DensityRiskResult:
    people: int
    zone: str
    max_capacity: int
    density_pct: float
    movement: MovementSpeed
    risk_level: RiskLevel
    risk_score: float

    def to_dict(self) -> dict:
        return {
            "people": self.people,
            "zone": self.zone,
            "max_capacity": self.max_capacity,
            "density_pct": round(self.density_pct, 1),
            "movement": self.movement.value,
            "risk_level": self.risk_level.value,
            "risk_score": round(self.risk_score, 1),
        }


def _load_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def _get_zone_capacity(zone_name: str, zones: list[dict]) -> int:
    for z in zones:
        if z["name"] == zone_name or z["id"] == zone_name:
            return z["max_capacity"]
    return 200


def _classify_risk(density_pct: float, thresholds: dict) -> RiskLevel:
    if density_pct >= thresholds.get("high", 90):
        return RiskLevel.CRITICAL
    if density_pct >= thresholds.get("medium", 70):
        return RiskLevel.HIGH
    if density_pct >= thresholds.get("low", 40):
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


def _movement_factor(movement: MovementSpeed) -> float:
    return {"SLOW": 0.0, "NORMAL": 0.5, "FAST": 1.0}[movement.value]


class DensityRiskAnalyzer:
    """Compute density percentage and risk score from crowd count."""

    def __init__(self):
        cfg = _load_config()
        self.zones = cfg["zones"]
        self.thresholds = cfg["risk_thresholds"]
        self._prev_boxes: list[list[float]] = []

    def estimate_movement(self, current_boxes: list[list[float]]) -> MovementSpeed:
        if not self._prev_boxes or not current_boxes:
            self._prev_boxes = current_boxes
            return MovementSpeed.NORMAL

        displacements = []
        for i, box in enumerate(current_boxes[: min(len(current_boxes), len(self._prev_boxes))]):
            prev = self._prev_boxes[i]
            cx = (box[0] + box[2]) / 2
            cy = (box[1] + box[3]) / 2
            pcx = (prev[0] + prev[2]) / 2
            pcy = (prev[1] + prev[3]) / 2
            displacements.append(((cx - pcx) ** 2 + (cy - pcy) ** 2) ** 0.5)

        self._prev_boxes = current_boxes
        avg_disp = sum(displacements) / len(displacements) if displacements else 0

        if avg_disp > 25:
            return MovementSpeed.FAST
        if avg_disp > 8:
            return MovementSpeed.NORMAL
        return MovementSpeed.SLOW

    def analyze(
        self,
        people_count: int,
        zone: str,
        bounding_boxes: list[list[float]] | None = None,
        exit_blocked: bool = False,
    ) -> DensityRiskResult:
        max_cap = _get_zone_capacity(zone, self.zones)
        density_pct = min(100.0, (people_count / max(max_cap, 1)) * 100)
        movement = self.estimate_movement(bounding_boxes or [])
        risk_level = _classify_risk(density_pct, self.thresholds)

        movement_factor = _movement_factor(movement)
        block_factor = 1.0 if exit_blocked else 0.0
        risk_score = min(100.0, 0.6 * density_pct + 30 * movement_factor + 10 * block_factor)

        return DensityRiskResult(
            people=people_count,
            zone=zone,
            max_capacity=max_cap,
            density_pct=density_pct,
            movement=movement,
            risk_level=risk_level,
            risk_score=risk_score,
        )
