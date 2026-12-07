"""Evidence fetching adapters (SEC, etc.)."""

from finverify.evidence.sec import SecCompanyFactsClient, SecError

__all__ = ["SecCompanyFactsClient", "SecError"]
