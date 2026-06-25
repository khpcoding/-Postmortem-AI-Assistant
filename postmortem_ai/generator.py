"""Expand raw incident notes into structured postmortem content via an LLM."""

from __future__ import annotations

import json
import os
from typing import Any

from .parser import Incident

SYSTEM_PROMPT = (
    "You are a senior site reliability engineer writing an internal incident "
    "postmortem. You are blameless, factual and concise. Expand the engineer's "
    "raw notes into a well-structured report. Never invent facts that are not "
    "supported by the notes; when something is unknown, say so plainly. "
    "Write the prose in clear professional English."
)

# The schema the model must return. Kept in the prompt so any capable
# chat/completions endpoint can satisfy it.
RESPONSE_SCHEMA = """
Return ONLY a JSON object with exactly these keys:

{
  "summary": "2-4 sentence executive summary of what happened and the blast radius",
  "technical_context": "short paragraph describing the systems involved and how they normally work",
  "detection": "how the incident was detected and how quickly",
  "impact": {
    "user": "user-facing impact",
    "technical": "technical/system impact",
    "business": "business impact (revenue, SLA, reputation)"
  },
  "timeline": [
    {"time": "HH:MM", "event": "what happened"}
  ],
  "root_cause": "the technical root cause, including contributing factors",
  "resolution": "how the incident was mitigated and resolved",
  "action_items": {
    "short_term": [
      {"action": "...", "owner": "team or person", "priority": "High|Medium|Low"}
    ],
    "long_term": [
      {"action": "...", "owner": "team or person", "priority": "High|Medium|Low"}
    ]
  },
  "lessons_learned": ["bullet point", "bullet point"],
  "classification": {
    "category": "e.g. Capacity / Configuration / Code defect / Dependency",
    "trigger": "what triggered it",
    "recurrence_risk": "High|Medium|Low",
    "detection_quality": "short assessment of how well monitoring performed"
  }
}
"""


class GenerationError(RuntimeError):
    """Raised when the report content could not be generated."""


def build_user_prompt(incident: Incident) -> str:
    """Assemble the user message handed to the model."""
    services = ", ".join(incident.affected_services) or "unspecified"
    return (
        f"Incident: {incident.title}\n"
        f"Date: {incident.date}\n"
        f"Severity: {incident.severity}\n"
        f"Window: {incident.start_time or '?'} - {incident.end_time or '?'} "
        f"(duration {incident.duration or 'unknown'})\n"
        f"Affected services: {services}\n"
        f"Owner team: {incident.owner_team or 'unspecified'}\n"
        f"Detected by: {incident.detected_by or 'unspecified'} "
        f"({incident.detection_method or 'unspecified'})\n"
        f"Customer reported: {incident.customer_reported or 'unknown'}\n\n"
        f"Raw engineer notes:\n{incident.notes}\n\n"
        f"{RESPONSE_SCHEMA}"
    )


def _call_openai(system: str, user: str, model: str) -> str:
    try:
        from openai import OpenAI
    except ImportError as exc:  # pragma: no cover - import guard
        raise GenerationError(
            "The 'openai' package is required for the openai provider. "
            "Install it with: pip install openai"
        ) from exc

    client = OpenAI()
    response = client.chat.completions.create(
        model=model,
        temperature=0.2,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    return response.choices[0].message.content or ""


def _call_anthropic(system: str, user: str, model: str) -> str:
    try:
        from anthropic import Anthropic
    except ImportError as exc:  # pragma: no cover - import guard
        raise GenerationError(
            "The 'anthropic' package is required for the anthropic provider. "
            "Install it with: pip install anthropic"
        ) from exc

    client = Anthropic()
    message = client.messages.create(
        model=model,
        max_tokens=2000,
        temperature=0.2,
        system=system + " Respond with a single JSON object and nothing else.",
        messages=[{"role": "user", "content": user}],
    )
    return "".join(block.text for block in message.content if block.type == "text")


_DEFAULT_MODELS = {
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-sonnet-latest",
}


def generate_sections(
    incident: Incident,
    *,
    provider: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    """Run the model and return the parsed section content as a dict."""
    provider = (provider or os.getenv("LLM_PROVIDER") or "openai").lower()
    model = model or os.getenv("LLM_MODEL") or _DEFAULT_MODELS.get(provider)
    if not model:
        raise GenerationError(f"No default model known for provider '{provider}'.")

    user_prompt = build_user_prompt(incident)

    if provider == "openai":
        raw = _call_openai(SYSTEM_PROMPT, user_prompt, model)
    elif provider == "anthropic":
        raw = _call_anthropic(SYSTEM_PROMPT, user_prompt, model)
    else:
        raise GenerationError(f"Unknown provider: {provider}")

    return parse_model_output(raw)


def parse_model_output(raw: str) -> dict[str, Any]:
    """Parse the model's JSON reply, tolerating stray prose or code fences."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise GenerationError("Model response did not contain a JSON object.")
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise GenerationError(f"Could not parse model JSON output: {exc}") from exc
    if not isinstance(data, dict):
        raise GenerationError("Model JSON output was not an object.")
    return data
