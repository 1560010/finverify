"""Runtime configuration for FinVerify."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_SEC_USER_AGENT = "FinVerify/0.1 (research; contact=finverify@example.com)"
DEFAULT_CACHE_DIR = Path.home() / ".cache" / "finverify"


@dataclass(frozen=True)
class Settings:
    sec_user_agent: str = DEFAULT_SEC_USER_AGENT
    cache_dir: Path = DEFAULT_CACHE_DIR
    fmp_sqlite_path: Path | None = None
    use_fmp_stub: bool = True
    llm_model: str | None = None
    llm_enabled: bool = False

    @classmethod
    def from_env(cls) -> Settings:
        cache = Path(os.environ.get("FINVERIFY_CACHE_DIR", str(DEFAULT_CACHE_DIR)))
        fmp_path_raw = os.environ.get("FINVERIFY_FMP_SQLITE")
        fmp_path = Path(fmp_path_raw) if fmp_path_raw else None
        use_stub = os.environ.get("FINVERIFY_FMP_STUB", "1").lower() not in {"0", "false", "no"}
        if fmp_path is not None:
            use_stub = False
        llm_model = os.environ.get("FINVERIFY_LLM_MODEL")
        llm_enabled = os.environ.get("FINVERIFY_LLM", "0").lower() in {"1", "true", "yes"}
        return cls(
            sec_user_agent=os.environ.get("FINVERIFY_SEC_USER_AGENT", DEFAULT_SEC_USER_AGENT),
            cache_dir=cache,
            fmp_sqlite_path=fmp_path,
            use_fmp_stub=use_stub,
            llm_model=llm_model,
            llm_enabled=llm_enabled,
        )
