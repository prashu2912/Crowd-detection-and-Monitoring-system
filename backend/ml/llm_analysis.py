"""Module 5: LLM Safety Analysis — combines crowd state, RL action, and RAG context."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass


@dataclass
class SafetyAnalysis:
    summary: str
    immediate_actions: list[str]
    evacuation_notes: str
    rag_sources: list[str]

    def to_dict(self) -> dict:
        return {
            "summary": self.summary,
            "immediate_actions": self.immediate_actions,
            "evacuation_notes": self.evacuation_notes,
            "rag_sources": self.rag_sources,
        }


def _rule_based_analysis(
    crowd_state: dict,
    rl_action: str,
    rag_context: str,
    rag_sources: list[str],
) -> SafetyAnalysis:
    """Fallback when no LLM API key is configured."""
    zone = crowd_state.get("zone", "Unknown")
    people = crowd_state.get("people", 0)
    density = crowd_state.get("density_pct", 0)
    risk = crowd_state.get("risk_level", "LOW")
    movement = crowd_state.get("movement", "NORMAL")

    summary = (
        f"{zone}: {people} people detected ({density}% capacity). "
        f"Risk level is {risk} with {movement} crowd movement. "
        f"System recommends: {rl_action}."
    )

    actions_map = {
        "MONITOR": ["Continue passive monitoring", "Log event to dashboard"],
        "ALERT_STAFF": [
            "Notify on-duty security staff",
            "Position marshals at zone entry points",
            "Prepare alternate route signage",
        ],
        "REDIRECT": [
            f"Open alternate gate for {zone}",
            "Deploy 2+ staff to redirect incoming flow",
            "Update digital signage within 15 seconds",
            "Monitor density every 30 seconds",
        ],
        "EVACUATE": [
            "Activate PA evacuation announcement",
            "Direct crowd to nearest marked exit",
            "Call emergency services if not already notified",
            "Conduct headcount at assembly point",
        ],
    }

    immediate = actions_map.get(rl_action, actions_map["MONITOR"])

    if risk in ("HIGH", "CRITICAL"):
        immediate.insert(0, f"URGENT: {risk} risk in {zone} — escalate to incident commander")

    evac_notes = (
        "If density exceeds 95% for 3+ minutes or exit flow stops, initiate partial evacuation. "
        "Refer to evacuation procedures for assembly point locations."
    )
    if "evacuation" in rag_context.lower() or "exit" in rag_context.lower():
        evac_notes += " Retrieved procedures apply to current conditions."

    return SafetyAnalysis(
        summary=summary,
        immediate_actions=immediate,
        evacuation_notes=evac_notes,
        rag_sources=rag_sources,
    )


def _call_llm(prompt: str) -> str | None:
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("GROQ_API_KEY")
    if not api_key:
        return None

    base_url = os.getenv("LLM_BASE_URL")
    model = os.getenv("LLM_MODEL", "gpt-4o-mini")

    if os.getenv("GROQ_API_KEY") and not os.getenv("OPENAI_API_KEY"):
        base_url = base_url or "https://api.groq.com/openai/v1"
        model = os.getenv("LLM_MODEL", "llama-3.1-8b-instant")

    try:
        from openai import OpenAI

        client = OpenAI(api_key=api_key, base_url=base_url)
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a crowd safety analyst. Respond ONLY with valid JSON: "
                        '{"summary": "...", "immediate_actions": ["..."], "evacuation_notes": "..."}'
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=500,
        )
        return response.choices[0].message.content
    except Exception:
        return None


def analyze_safety(
    crowd_state: dict,
    rl_action: str,
    rag_context: str,
    rag_sources: list[str],
) -> SafetyAnalysis:
    prompt = f"""Analyze this crowd safety situation:

Zone: {crowd_state.get('zone')}
People: {crowd_state.get('people')}
Density: {crowd_state.get('density_pct')}%
Risk: {crowd_state.get('risk_level')}
Movement: {crowd_state.get('movement')}
RL Recommendation: {rl_action}

Relevant safety procedures:
{rag_context}

Provide a concise safety analysis with summary, immediate actions (list), and evacuation notes."""

    llm_response = _call_llm(prompt)

    if llm_response:
        try:
            text = llm_response.strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            data = json.loads(text)
            return SafetyAnalysis(
                summary=data.get("summary", ""),
                immediate_actions=data.get("immediate_actions", []),
                evacuation_notes=data.get("evacuation_notes", ""),
                rag_sources=rag_sources,
            )
        except (json.JSONDecodeError, KeyError):
            pass

    return _rule_based_analysis(crowd_state, rl_action, rag_context, rag_sources)
