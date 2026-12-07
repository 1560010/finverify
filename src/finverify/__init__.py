"""FinVerify — US-equity financial claim verification engine."""

from __future__ import annotations

__version__ = "0.1.0"


def main() -> None:
    """Entry point shim; prefer `finverify.cli:app` via the console script."""
    from finverify.cli import app

    app()
