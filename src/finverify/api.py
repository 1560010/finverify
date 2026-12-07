"""FastAPI app: same verification pipeline as `finverify check`."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from finverify import __version__
from finverify.config import Settings
from finverify.fmp.factory import create_fmp_reader
from finverify.logging_config import get_logger, setup_logging
from finverify.models import VerificationResult
from finverify.report import render_markdown_report
from finverify.verifier import verify_claim

logger = get_logger("api")
STATIC_DIR = Path(__file__).resolve().parent / "static"


class CheckRequest(BaseModel):
    claim: str = Field(..., min_length=1, description="Natural-language financial claim")
    ticker: str = Field(..., min_length=1, max_length=12, description="US equity ticker")
    fiscal_year: int | None = Field(None, ge=1990, le=2100)
    use_stub: bool = True
    fmp_sqlite: str | None = None
    llm: bool = False


class CheckResponse(BaseModel):
    result: dict[str, Any]
    markdown: str


def create_app() -> FastAPI:
    setup_logging(verbose=False)
    app = FastAPI(
        title="FinVerify",
        description="US-equity financial claim verification API",
        version=__version__,
    )

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.post("/api/check", response_model=CheckResponse)
    def api_check(body: CheckRequest) -> CheckResponse:
        ticker = body.ticker.strip().upper()
        claim = body.claim.strip()
        if not claim or not ticker:
            raise HTTPException(status_code=400, detail="claim and ticker are required")

        base = Settings.from_env()
        fmp_path = Path(body.fmp_sqlite) if body.fmp_sqlite else base.fmp_sqlite_path
        settings = Settings(
            sec_user_agent=base.sec_user_agent,
            cache_dir=base.cache_dir,
            fmp_sqlite_path=fmp_path,
            use_fmp_stub=False if fmp_path else body.use_stub,
            llm_model=base.llm_model,
            llm_enabled=body.llm or base.llm_enabled,
        )

        fmp = create_fmp_reader(
            settings,
            sqlite_path=fmp_path,
            use_stub=settings.use_fmp_stub,
        )
        try:
            result: VerificationResult = verify_claim(
                claim,
                ticker,
                settings=settings,
                fmp_reader=fmp,
                fiscal_year=body.fiscal_year,
            )
        except Exception as exc:
            logger.exception("Verification failed")
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        finally:
            fmp.close()

        payload = result.model_dump(mode="json")
        return CheckResponse(result=payload, markdown=render_markdown_report(result))

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

        @app.get("/")
        def index() -> FileResponse:
            return FileResponse(STATIC_DIR / "index.html")

    return app


app = create_app()
