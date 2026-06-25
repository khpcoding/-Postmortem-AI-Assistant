"""Command-line interface for postmortem-ai."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import click
from jinja2 import Environment, PackageLoader, select_autoescape
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from . import __version__
from .generator import GenerationError, generate_sections
from .parser import Incident, IncidentParseError, parse_incident

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover - dotenv is optional at runtime
    pass

console = Console()
err_console = Console(stderr=True)


def _environment() -> Environment:
    return Environment(
        loader=PackageLoader("postmortem_ai", "templates"),
        autoescape=select_autoescape(enabled_extensions=()),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )


def render_report(incident: Incident, sections: dict[str, Any]) -> str:
    """Render the markdown report from the incident and generated sections."""
    template = _environment().get_template("report.md.j2")
    return template.render(incident=incident, s=sections)


@click.group()
@click.version_option(__version__, prog_name="postmortem-ai")
def cli() -> None:
    """Generate structured postmortem reports from raw incident notes."""


@cli.command()
@click.option(
    "--input",
    "-i",
    "input_path",
    required=True,
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Path to the incident YAML file.",
)
@click.option(
    "--output",
    "-o",
    "output_path",
    type=click.Path(dir_okay=False, path_type=Path),
    help="Where to write the report. Prints to stdout if omitted.",
)
@click.option(
    "--provider",
    type=click.Choice(["openai", "anthropic"], case_sensitive=False),
    default=None,
    help="LLM provider to use. Defaults to $LLM_PROVIDER or openai.",
)
@click.option(
    "--model",
    default=None,
    help="Model name override. Defaults to $LLM_MODEL or the provider default.",
)
def generate(
    input_path: Path,
    output_path: Path | None,
    provider: str | None,
    model: str | None,
) -> None:
    """Generate a postmortem report from an incident file."""
    try:
        incident = parse_incident(input_path)
    except IncidentParseError as exc:
        err_console.print(f"[bold red]Input error:[/] {exc}")
        sys.exit(1)

    err_console.print(
        Panel.fit(
            f"[bold]{incident.title}[/]\n{incident.severity} · {incident.date}",
            title="Reading incident",
            border_style="cyan",
        )
    )

    try:
        with console.status("[cyan]Generating report…", spinner="dots"):
            sections = generate_sections(incident, provider=provider, model=model)
            report = render_report(incident, sections)
    except GenerationError as exc:
        err_console.print(f"[bold red]Generation error:[/] {exc}")
        sys.exit(2)
    except Exception as exc:  # noqa: BLE001 - surface a clean message to the user
        err_console.print(f"[bold red]Unexpected error:[/] {exc}")
        sys.exit(3)

    if output_path:
        output_path.write_text(report, encoding="utf-8")
        err_console.print(f"[bold green]✓[/] Report written to [bold]{output_path}[/]")
    else:
        console.print(Markdown(report))


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
