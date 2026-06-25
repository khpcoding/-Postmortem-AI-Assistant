# postmortem-ai

A command-line tool that turns the messy notes you scribble during an incident
into a clean, structured postmortem report. Drop your raw observations into a
small YAML file and `postmortem-ai` produces a Markdown document following a
consistent, review-ready template.

## Why

Right after an incident, the facts are fresh but scattered: a few log lines, a
metric that spiked, what you tried, what finally worked. Writing those up into a
proper postmortem is tedious and easy to put off. This tool keeps the structure
consistent across every incident so reviews are faster and nothing important is
left out.

## Features

- Single YAML file in, polished Markdown out
- Fixed 10-section report layout (summary, context, detection, impact,
  timeline, root cause, resolution, action items, lessons learned,
  classification)
- Blameless, factual tone
- Pluggable backend — OpenAI by default, optional Anthropic support
- Pretty terminal preview powered by Rich

## Installation

```bash
git clone https://github.com/khpcoding/-Postmortem-AI-Assistant.git
cd -Postmortem-AI-Assistant
python -m venv .venv && source .venv/bin/activate
pip install -e .
```

To include the optional Anthropic backend:

```bash
pip install -e ".[anthropic]"
```

## Configuration

Copy the example environment file and add your API key:

```bash
cp .env.example .env
```

```dotenv
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
```

## Usage

Write an incident file (see [`examples/sample_incident.yaml`](examples/sample_incident.yaml)):

```yaml
title: Payment service outage
date: 2024-06-20
start_time: "14:30"
end_time: "15:17"
severity: P1
affected_services: [payment-api, checkout]
owner_team: platform
detected_by: Grafana Alert
detection_method: Automated monitoring
customer_reported: No

notes: |
  - CPU on payment-api climbed to 95%
  - Elasticsearch logs showed "connection pool exhausted"
  - Customers were unable to complete payments
  - A rolling restart brought the service back temporarily
  - Permanent fix: tune the database connection pooling
```

Generate the report:

```bash
postmortem-ai generate --input incident.yaml --output report.md
```

Omit `--output` to print a rendered preview straight to the terminal. Use
`--provider anthropic` or `--model <name>` to override the defaults.

### Input fields

| Field | Required | Description |
|-------|----------|-------------|
| `title` | yes | Short incident name |
| `date` | yes | Date the incident occurred |
| `severity` | yes | Severity level, e.g. `P1` |
| `notes` | yes | Raw notes — the more detail, the better |
| `start_time` / `end_time` | no | `HH:MM`, used to compute duration |
| `affected_services` | no | List or comma-separated string |
| `owner_team` | no | Team that owns the affected service |
| `detected_by` | no | Who or what first noticed |
| `detection_method` | no | How it was detected |
| `customer_reported` | no | Whether a customer reported it |

## Development

```bash
pip install -e ".[dev]"
pytest
```

## Project layout

```
postmortem_ai/
  cli.py            # Click entry point
  generator.py      # Backend integration
  parser.py         # YAML input parsing and validation
  templates/
    report.md.j2    # Report layout
examples/
  sample_incident.yaml
tests/
```

## License

MIT
