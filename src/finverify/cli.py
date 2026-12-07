"""Typer CLI for FinVerify."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.markdown import Markdown

from finverify import __version__
from finverify.config import Settings
from finverify.fmp.factory import create_fmp_reader
from finverify.logging_config import setup_logging
from finverify.report import render_markdown_report
from finverify.verifier import verify_claim

app = typer.Typer(
    name="finverify",
    help="Verify US-equity financial claims against SEC evidence with FMP cross-check.",
    add_completion=False,
    no_args_is_help=True,
)
console = Console()
err_console = Console(stderr=True)


@app.callback()
def main_callback() -> None:
    """FinVerify CLI."""


@app.command("version")
def version_cmd() -> None:
    """Print package version."""
    console.print(__version__)


@app.command("check")
def check_cmd(
    claim: str = typer.Argument(..., help="Natural-language financial claim to verify."),
    ticker: str = typer.Option(..., "--ticker", "-t", help="US equity ticker, e.g. AAPL."),
    output: Path | None = typer.Option(
        None,
        "--output",
        "-o",
        help="Write Markdown report to this path (also printed).",
    ),
    fmp_sqlite: Path | None = typer.Option(
        None,
        "--fmp-sqlite",
        help="Path to a local FMP SQLite DB (see fmp/base.py schema). Overrides stub.",
    ),
    use_stub: bool = typer.Option(
        True,
        "--use-stub/--no-stub",
        help="Use bundled sample FMP SQLite when no --fmp-sqlite is given.",
    ),
    fiscal_year: int | None = typer.Option(
        None,
        "--fiscal-year",
        help="Override / supply fiscal year when the claim omits one.",
    ),
    llm: bool = typer.Option(
        False,
        "--llm/--no-llm",
        help="Enable optional litellm assist for claim parsing.",
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable debug logging."),
) -> None:
    """Verify a claim and emit an evidence-backed Markdown report."""
    setup_logging(verbose=verbose)
    base = Settings.from_env()
    settings = Settings(
        sec_user_agent=base.sec_user_agent,
        cache_dir=base.cache_dir,
        fmp_sqlite_path=fmp_sqlite or base.fmp_sqlite_path,
        use_fmp_stub=False if fmp_sqlite else use_stub,
        llm_model=base.llm_model,
        llm_enabled=llm or base.llm_enabled,
    )

    fmp = create_fmp_reader(settings, sqlite_path=fmp_sqlite, use_stub=settings.use_fmp_stub)
    try:
        result = verify_claim(
            claim,
            ticker,
            settings=settings,
            fmp_reader=fmp,
            fiscal_year=fiscal_year,
        )
    finally:
        fmp.close()

    report = render_markdown_report(result)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(report, encoding="utf-8")
        err_console.print(f"[green]Wrote report to {output}[/green]")

    console.print(Markdown(report))

    # Non-zero exit for clear negative outcomes (still success for doubtful/unverifiable).
    if result.verdict.value == "not_supported":
        raise typer.Exit(code=2)


@app.command("serve")
def serve_cmd(
    host: str = typer.Option("127.0.0.1", "--host", help="Bind host."),
    port: int = typer.Option(8000, "--port", "-p", help="Bind port."),
    reload: bool = typer.Option(False, "--reload", help="Auto-reload on code changes."),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable debug logging."),
) -> None:
    """Start the FinVerify web UI + JSON API (FastAPI / Uvicorn)."""
    setup_logging(verbose=verbose)
    try:
        import uvicorn
    except ImportError as exc:  # pragma: no cover
        err_console.print("[red]uvicorn is required. Run: uv sync[/red]")
        raise typer.Exit(code=1) from exc

    console.print(f"[green]FinVerify UI[/green] → http://{host}:{port}/")
    console.print(f"API health → http://{host}:{port}/api/health")
    uvicorn.run(
        "finverify.api:app",
        host=host,
        port=port,
        reload=reload,
        log_level="debug" if verbose else "info",
    )


if __name__ == "__main__":
    app()
