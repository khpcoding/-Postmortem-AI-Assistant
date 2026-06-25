import pytest

from postmortem_ai.cli import render_report
from postmortem_ai.generator import (
    GenerationError,
    build_user_prompt,
    parse_model_output,
)
from postmortem_ai.parser import Incident


@pytest.fixture
def incident():
    return Incident(
        title="Payment service outage",
        date="2024-06-20",
        severity="P1",
        notes="- CPU spiked\n- pool exhausted",
        start_time="14:30",
        end_time="15:17",
        affected_services=["payment-api", "checkout"],
        owner_team="platform",
        detected_by="Grafana Alert",
        detection_method="Automated monitoring",
        customer_reported="No",
    )


@pytest.fixture
def sections():
    return {
        "summary": "Payment API ran out of database connections.",
        "technical_context": "payment-api talks to a pooled Postgres backend.",
        "detection": "A Grafana alert fired within two minutes.",
        "impact": {
            "user": "Customers could not pay.",
            "technical": "Connection pool exhausted.",
            "business": "Lost checkout revenue for ~47 minutes.",
        },
        "timeline": [
            {"time": "14:30", "event": "CPU on payment-api reached 95%."},
            {"time": "15:17", "event": "Service restored after restart."},
        ],
        "root_cause": "Connection pool was undersized for peak load.",
        "resolution": "Rolling restart restored service; pooling to be tuned.",
        "action_items": {
            "short_term": [
                {"action": "Add pool saturation alert", "owner": "platform", "priority": "High"}
            ],
            "long_term": [
                {"action": "Adopt PgBouncer", "owner": "platform", "priority": "Medium"}
            ],
        },
        "lessons_learned": ["Pool limits need headroom for peak traffic."],
        "classification": {
            "category": "Capacity",
            "trigger": "Traffic spike",
            "recurrence_risk": "Medium",
            "detection_quality": "Good — alert fired quickly.",
        },
    }


def test_build_user_prompt_includes_key_fields(incident):
    prompt = build_user_prompt(incident)
    assert "Payment service outage" in prompt
    assert "payment-api, checkout" in prompt
    assert "47m" in prompt
    assert "pool exhausted" in prompt


def test_parse_model_output_plain_json():
    data = parse_model_output('{"summary": "ok"}')
    assert data["summary"] == "ok"


def test_parse_model_output_with_code_fence():
    data = parse_model_output('```json\n{"summary": "ok"}\n```')
    assert data["summary"] == "ok"


def test_parse_model_output_with_surrounding_prose():
    data = parse_model_output('Here you go:\n{"summary": "ok"}\nThanks!')
    assert data["summary"] == "ok"


def test_parse_model_output_invalid_raises():
    with pytest.raises(GenerationError):
        parse_model_output("no json here")


def test_render_report_contains_all_sections(incident, sections):
    report = render_report(incident, sections)

    assert "# Postmortem: Payment service outage" in report
    for heading in (
        "## 1. Incident Summary",
        "## 2. Technical Context",
        "## 3. Detection",
        "## 4. Impact",
        "## 5. Timeline",
        "## 6. Technical Root Cause",
        "## 7. Resolution",
        "## 8. Action Items",
        "## 9. Lessons Learned",
        "## 10. Classification",
    ):
        assert heading in report

    assert "| 14:30 | CPU on payment-api reached 95%. |" in report
    assert "Add pool saturation alert" in report
    assert "PgBouncer" in report
