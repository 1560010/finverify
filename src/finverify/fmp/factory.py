"""Factory for FMP readers based on settings / CLI flags."""

from __future__ import annotations

from pathlib import Path

from finverify.config import Settings
from finverify.fmp.base import FmpReader
from finverify.fmp.sqlite import SqliteFmpReader
from finverify.fmp.stub import StubFmpReader
from finverify.logging_config import get_logger

logger = get_logger("fmp.factory")


def create_fmp_reader(
    settings: Settings | None = None,
    *,
    sqlite_path: Path | str | None = None,
    use_stub: bool | None = None,
) -> FmpReader:
    cfg = settings or Settings.from_env()
    path = Path(sqlite_path) if sqlite_path else cfg.fmp_sqlite_path
    stub = cfg.use_fmp_stub if use_stub is None else use_stub

    if path is not None:
        logger.info("Using configured FMP SQLite: %s", path)
        return SqliteFmpReader(Path(path))
    if stub:
        return StubFmpReader()
    raise RuntimeError(
        "No FMP store configured. Set FINVERIFY_FMP_SQLITE or pass --fmp-sqlite, "
        "or keep the default stub (FINVERIFY_FMP_STUB=1)."
    )
