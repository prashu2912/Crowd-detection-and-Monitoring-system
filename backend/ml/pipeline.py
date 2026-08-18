"""Full pipeline: Detection → Density → RL → RAG → LLM."""

from __future__ import annotations

import base64

from ml.density_risk import DensityRiskAnalyzer
from ml.llm_analysis import analyze_safety
from ml.rag.rag_system import get_rag
from ml.rl_agent import get_agent


class SafetyPipeline:
    """Orchestrates all 5 AI modules."""

    def __init__(self):
        self.analyzer = DensityRiskAnalyzer()
        self.rl_agent = get_agent()
        self.rag = get_rag()
        self._detector = None

    @property
    def detector(self):
        if self._detector is None:
            from ml.detection import CrowdDetector

            self._detector = CrowdDetector()
        return self._detector

    def run_on_frame(self, frame, zone: str | None = None) -> dict:
        import cv2

        detection = self.detector.detect_frame(frame, target_zone=zone)
        density = self.analyzer.analyze(
            people_count=detection.people_count,
            zone=detection.zone,
            bounding_boxes=detection.bounding_boxes,
        )
        rl = self.rl_agent.recommend(
            people=density.people,
            density_pct=density.density_pct,
            risk_level=density.risk_level.value,
            movement=density.movement.value,
        )
        crowd_state = density.to_dict()
        rag_context = self.rag.build_context(crowd_state, rl.action.value)
        rag_chunks = self.rag.query(
            f"{density.risk_level.value} risk {rl.action.value} {detection.zone}", top_k=3
        )
        rag_sources = [c.source for c in rag_chunks]
        safety = analyze_safety(crowd_state, rl.action.value, rag_context, rag_sources)

        annotated_b64 = None
        if detection.frame_annotated is not None:
            _, buf = cv2.imencode(".jpg", detection.frame_annotated)
            annotated_b64 = base64.b64encode(buf).decode("utf-8")

        return {
            "detection": {
                "people_count": detection.people_count,
                "zone": detection.zone,
                "bounding_boxes": detection.bounding_boxes,
            },
            "density_risk": crowd_state,
            "rl_recommendation": rl.to_dict(),
            "rag_context": rag_context[:500] + "..." if len(rag_context) > 500 else rag_context,
            "safety_analysis": safety.to_dict(),
            "annotated_frame": annotated_b64,
        }

    def run_demo(self, zone: str = "Gate 2") -> dict:
        """Demo mode with simulated crowd data (no camera needed)."""
        people = 180
        density_pct = 87.0
        from ml.density_risk import DensityRiskResult, MovementSpeed, RiskLevel

        density = DensityRiskResult(
            people=people,
            zone=zone,
            max_capacity=200,
            density_pct=density_pct,
            movement=MovementSpeed.FAST,
            risk_level=RiskLevel.HIGH,
            risk_score=82.0,
        )
        rl = self.rl_agent.recommend(people, density_pct, "HIGH", "FAST")
        crowd_state = density.to_dict()
        rag_context = self.rag.build_context(crowd_state, rl.action.value)
        rag_chunks = self.rag.query(f"HIGH risk REDIRECT {zone}", top_k=3)
        safety = analyze_safety(crowd_state, rl.action.value, rag_context, [c.source for c in rag_chunks])

        return {
            "detection": {"people_count": people, "zone": zone, "bounding_boxes": []},
            "density_risk": crowd_state,
            "rl_recommendation": rl.to_dict(),
            "rag_context": rag_context[:500],
            "safety_analysis": safety.to_dict(),
            "annotated_frame": None,
        }


_pipeline: SafetyPipeline | None = None


def get_pipeline() -> SafetyPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = SafetyPipeline()
    return _pipeline
