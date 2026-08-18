"""Module 3: RL Recommendation — tabular Q-learning for crowd safety actions."""

from __future__ import annotations

import json
import pickle
import random
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

MODEL_PATH = Path(__file__).resolve().parent / "rl_qtable.pkl"


class Action(str, Enum):
    MONITOR = "MONITOR"
    ALERT_STAFF = "ALERT_STAFF"
    REDIRECT = "REDIRECT"
    EVACUATE = "EVACUATE"


ACTIONS = list(Action)


@dataclass
class RLRecommendation:
    action: Action
    confidence: float
    reason: str

    def to_dict(self) -> dict:
        return {
            "action": self.action.value,
            "confidence": round(self.confidence, 2),
            "reason": self.reason,
        }


def _discretize_state(
    people: int,
    density_pct: float,
    risk_level: str,
    movement: str,
) -> tuple:
    people_bucket = min(people // 50, 5)
    density_bucket = min(int(density_pct // 20), 4)
    risk_map = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}
    move_map = {"SLOW": 0, "NORMAL": 1, "FAST": 2}
    return (people_bucket, density_bucket, risk_map.get(risk_level, 0), move_map.get(movement, 1))


class CrowdSafetyAgent:
    """Q-learning agent for crowd management recommendations."""

    def __init__(self, alpha: float = 0.1, gamma: float = 0.9, epsilon: float = 0.1):
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.q_table: dict[tuple, list[float]] = {}

    def _get_q(self, state: tuple) -> list[float]:
        if state not in self.q_table:
            self.q_table[state] = [0.0] * len(ACTIONS)
        return self.q_table[state]

    def choose_action(self, state: tuple, explore: bool = False) -> int:
        if explore and random.random() < self.epsilon:
            return random.randint(0, len(ACTIONS) - 1)
        q = self._get_q(state)
        return max(range(len(q)), key=lambda i: q[i])

    def update(self, state: tuple, action: int, reward: float, next_state: tuple) -> None:
        q = self._get_q(state)
        next_q = self._get_q(next_state)
        q[action] += self.alpha * (reward + self.gamma * max(next_q) - q[action])

    def save(self, path: Path = MODEL_PATH) -> None:
        with open(path, "wb") as f:
            pickle.dump(self.q_table, f)

    def load(self, path: Path = MODEL_PATH) -> bool:
        if not path.exists():
            return False
        with open(path, "rb") as f:
            self.q_table = pickle.load(f)
        return True

    def recommend(
        self,
        people: int,
        density_pct: float,
        risk_level: str,
        movement: str,
    ) -> RLRecommendation:
        state = _discretize_state(people, density_pct, risk_level, movement)
        action_idx = self.choose_action(state, explore=False)
        q = self._get_q(state)
        max_q = max(q) if q else 0
        min_q = min(q) if q else 0
        spread = max_q - min_q
        confidence = min(0.99, 0.5 + spread * 0.1) if max_q > 0 else 0.6

        action = ACTIONS[action_idx]
        reason = (
            f"State: {people} people, {density_pct:.0f}% density, "
            f"{risk_level} risk, {movement} movement → {action.value}"
        )
        return RLRecommendation(action=action, confidence=confidence, reason=reason)


def _simulate_reward(action: Action, density_pct: float, risk_level: str) -> float:
    """Reward shaping for training."""
    optimal = {
        "LOW": Action.MONITOR,
        "MEDIUM": Action.ALERT_STAFF,
        "HIGH": Action.REDIRECT,
        "CRITICAL": Action.EVACUATE,
    }
    if action == optimal.get(risk_level, Action.MONITOR):
        return 10.0
    if risk_level == "CRITICAL" and action == Action.EVACUATE:
        return 15.0
    if density_pct > 85 and action in (Action.REDIRECT, Action.EVACUATE):
        return 5.0
    if density_pct < 30 and action == Action.MONITOR:
        return 5.0
    return -5.0


def train_agent(episodes: int = 2000) -> CrowdSafetyAgent:
    """Train Q-table on synthetic crowd scenarios."""
    agent = CrowdSafetyAgent(epsilon=0.3)

    for _ in range(episodes):
        people = random.randint(10, 250)
        density = random.uniform(10, 100)
        risk = random.choice(["LOW", "MEDIUM", "HIGH", "CRITICAL"])
        movement = random.choice(["SLOW", "NORMAL", "FAST"])

        state = _discretize_state(people, density, risk, movement)
        action_idx = agent.choose_action(state, explore=True)
        action = ACTIONS[action_idx]
        reward = _simulate_reward(action, density, risk)

        next_people = max(0, people + random.randint(-20, 30))
        next_density = min(100, max(0, density + random.uniform(-15, 15)))
        next_risk = random.choice(["LOW", "MEDIUM", "HIGH", "CRITICAL"])
        next_movement = random.choice(["SLOW", "NORMAL", "FAST"])
        next_state = _discretize_state(next_people, next_density, next_risk, next_movement)

        agent.update(state, action_idx, reward, next_state)

    agent.save()
    return agent


def get_agent() -> CrowdSafetyAgent:
    """Load trained agent or train + save if missing."""
    agent = CrowdSafetyAgent()
    if not agent.load():
        agent = train_agent()
    return agent


if __name__ == "__main__":
    agent = train_agent()
    print(f"Trained Q-table with {len(agent.q_table)} states")
    sample = agent.recommend(180, 87, "HIGH", "FAST")
    print(json.dumps(sample.to_dict(), indent=2))
