import textwrap

import pytest

from postmortem_ai.parser import IncidentParseError, parse_incident


def _write(tmp_path, content):
    path = tmp_path / "incident.yaml"
    path.write_text(textwrap.dedent(content), encoding="utf-8")
    return path


def test_parse_valid_incident(tmp_path):
    path = _write(
        tmp_path,
        """
        title: Payment service outage
        date: 2024-06-20
        start_time: "14:30"
        end_time: "15:17"
        severity: P1
        affected_services: [payment-api, checkout]
        owner_team: platform
        customer_reported: No
        notes: |
          - CPU spiked
          - pool exhausted
        """,
    )
    incident = parse_incident(path)

    assert incident.title == "Payment service outage"
    assert incident.severity == "P1"
    assert incident.affected_services == ["payment-api", "checkout"]
    assert incident.duration == "47m"
    assert "CPU spiked" in incident.notes


def test_customer_reported_bool_is_normalized(tmp_path):
    path = _write(
        tmp_path,
        """
        title: Cache miss storm
        date: 2024-07-01
        severity: P2
        customer_reported: true
        notes: something happened
        """,
    )
    incident = parse_incident(path)
    assert incident.customer_reported == "Yes"


def test_services_can_be_comma_string(tmp_path):
    path = _write(
        tmp_path,
        """
        title: DNS blip
        date: 2024-07-02
        severity: P3
        affected_services: "api, web, worker"
        notes: dns flaked
        """,
    )
    incident = parse_incident(path)
    assert incident.affected_services == ["api", "web", "worker"]


def test_missing_required_field_raises(tmp_path):
    path = _write(
        tmp_path,
        """
        title: Incomplete incident
        severity: P1
        notes: missing the date
        """,
    )
    with pytest.raises(IncidentParseError, match="date"):
        parse_incident(path)


def test_missing_file_raises(tmp_path):
    with pytest.raises(IncidentParseError, match="not found"):
        parse_incident(tmp_path / "nope.yaml")


def test_non_mapping_raises(tmp_path):
    path = _write(tmp_path, "- just\n- a\n- list\n")
    with pytest.raises(IncidentParseError, match="mapping"):
        parse_incident(path)
