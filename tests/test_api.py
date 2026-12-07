from fastapi.testclient import TestClient

from finverify.api import create_app


def test_health() -> None:
    client = TestClient(create_app())
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_index_served() -> None:
    client = TestClient(create_app())
    res = client.get("/")
    assert res.status_code == 200
    assert "FinVerify" in res.text


def test_check_endpoint_uses_pipeline() -> None:
    client = TestClient(create_app())
    res = client.post(
        "/api/check",
        json={
            "claim": "Apple reported about $391 billion in revenue for FY2024",
            "ticker": "AAPL",
            "use_stub": True,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert "result" in body and "markdown" in body
    result = body["result"]
    assert result["ticker"] == "AAPL"
    assert result["verdict"] in {
        "supported",
        "partially_supported",
        "not_supported",
        "unverifiable",
        "data_source_doubtful",
    }
    assert result["data_quality"]["level"] in {"High", "Medium", "Low"}
    # Live SEC path should attach accession when network/cache available
    if result.get("sec_fact"):
        assert result["sec_fact"]["evidence"].get("accession_number")
