"""Module 1: Crowd Detection using YOLOv8."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "zones.json"


@dataclass
class Detection:
    bbox: list[float]
    confidence: float
    zone: str | None = None


@dataclass
class CrowdDetectionResult:
    people_count: int
    zone: str
    bounding_boxes: list[list[float]] = field(default_factory=list)
    detections: list[Detection] = field(default_factory=list)
    frame_annotated: Any = None


def _load_zones() -> list[dict]:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)["zones"]


def _point_in_polygon(x: float, y: float, polygon: list[list[float]]) -> bool:
    inside = False
    n = len(polygon)
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]
        if ((y1 > y) != (y2 > y)) and (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-9) + x1):
            inside = not inside
    return inside


def _assign_zone(cx: float, cy: float, zones: list[dict]) -> str | None:
    for zone in zones:
        if _point_in_polygon(cx, cy, zone["polygon"]):
            return zone["name"]
    return None


class CrowdDetector:
    """Detect people in video frames and count per zone."""

    def __init__(self, model_name: str = "yolov8n.pt", conf: float = 0.4):
        self.conf = conf
        self.zones = _load_zones()
        self._model = None
        self._model_name = model_name

    @property
    def model(self):
        if self._model is None:
            from ultralytics import YOLO

            self._model = YOLO(self._model_name)
        return self._model

    def detect_frame(self, frame: np.ndarray, target_zone: str | None = None) -> CrowdDetectionResult:
        h, w = frame.shape[:2]
        results = self.model(frame, conf=self.conf, classes=[0], verbose=False)[0]

        detections: list[Detection] = []
        zone_counts: dict[str, int] = {z["name"]: 0 for z in self.zones}

        annotated = frame.copy()

        if results.boxes is not None:
            for box in results.boxes:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                conf = float(box.conf[0])
                cx = ((x1 + x2) / 2) / w
                cy = ((y1 + y2) / 2) / h
                zone = _assign_zone(cx, cy, self.zones)

                det = Detection(
                    bbox=[x1, y1, x2, y2],
                    confidence=conf,
                    zone=zone,
                )
                detections.append(det)

                if zone:
                    zone_counts[zone] = zone_counts.get(zone, 0) + 1

                color = (0, 255, 0) if zone else (128, 128, 128)
                cv2.rectangle(annotated, (int(x1), int(y1)), (int(x2), int(y2)), color, 2)
                label = f"person {conf:.2f}" + (f" [{zone}]" if zone else "")
                cv2.putText(annotated, label, (int(x1), int(y1) - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

        self._draw_zones(annotated, w, h)

        if target_zone:
            primary_zone = target_zone
            count = zone_counts.get(target_zone, 0)
        else:
            primary_zone = max(zone_counts, key=zone_counts.get) if zone_counts else "Unknown"
            count = zone_counts.get(primary_zone, 0)

        zone_boxes = [d.bbox for d in detections if d.zone == primary_zone or not target_zone]

        return CrowdDetectionResult(
            people_count=count,
            zone=primary_zone,
            bounding_boxes=zone_boxes,
            detections=detections,
            frame_annotated=annotated,
        )

    def _draw_zones(self, frame: np.ndarray, w: int, h: int) -> None:
        for zone in self.zones:
            pts = np.array([[int(x * w), int(y * h)] for x, y in zone["polygon"]], np.int32)
            cv2.polylines(frame, [pts], True, (255, 200, 0), 2)
            cx = int(np.mean(pts[:, 0]))
            cy = int(np.mean(pts[:, 1]))
            cv2.putText(frame, zone["name"], (cx - 30, cy), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 200, 0), 2)

    def detect_video_source(self, source: int | str = 0, max_frames: int = 1):
        cap = cv2.VideoCapture(source)
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open video source: {source}")

        results_list = []
        for _ in range(max_frames):
            ret, frame = cap.read()
            if not ret:
                break
            results_list.append(self.detect_frame(frame))

        cap.release()
        return results_list[-1] if results_list else None
