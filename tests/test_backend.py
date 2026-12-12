import asyncio
import io

import httpx

from backend.extractor import ExtractionError, extract_invoice, parse_llm_json
from backend.main import app
from backend.schemas import InvoiceData, LineItem
from backend.validator import validate_invoice


def _request(method: str, path: str, **kwargs) -> httpx.Response:
    async def _call() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
            return await ac.request(method, path, **kwargs)

    return asyncio.run(_call())


def test_health_endpoint():
    res = _request("GET", "/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_validator_high_confidence_valid_invoice():
    invoice = InvoiceData(
        vendor="Acme Corp",
        invoice_number="INV-100",
        date="2026-11-18",
        line_items=[
            LineItem(description="Widget A", quantity=2, unit_price=50.0, amount=100.0),
            LineItem(description="Widget B", quantity=1, unit_price=25.0, amount=25.0),
        ],
        tax=10.0,
        total=135.0,
    )
    result = validate_invoice(invoice)
    assert result.has_mismatch is False
    assert result.calculated_total == 135.0
    assert result.date_valid is True
    assert result.missing_fields == []
    assert result.confidence == "HIGH"


def test_validator_zero_tax_valid():
    invoice = InvoiceData(
        vendor="Zero Tax Co",
        invoice_number="ZT-1",
        date="2026-12-01",
        line_items=[
            LineItem(description="Service", quantity=1, unit_price=200, amount=200)
        ],
        tax=0.0,
        total=200.0,
    )
    result = validate_invoice(invoice)
    assert result.has_mismatch is False
    assert result.confidence == "HIGH"


def test_validator_sum_mismatch_flagged():
    invoice = InvoiceData(
        vendor="Broken Math LLC",
        invoice_number="BM-42",
        date="2026-11-10",
        line_items=[
            LineItem(description="Item", quantity=1, unit_price=100, amount=100)
        ],
        tax=10.0,
        total=125.0,
    )
    result = validate_invoice(invoice)
    assert result.has_mismatch is True
    assert result.calculated_total == 110.0
    assert "Mismatch: line items plus tax = 110.00, total reads 125.00." in (
        result.mismatch_message or ""
    )
    assert result.confidence == "MEDIUM"


def test_validator_invalid_date_and_missing_fields():
    invoice = InvoiceData(
        vendor=None,
        invoice_number="",
        date="18-11-2026",
        line_items=[
            LineItem(description="Item", quantity=1, unit_price=10, amount=10)
        ],
        tax=0.0,
        total=10.0,
    )
    result = validate_invoice(invoice)
    assert result.date_valid is False
    assert "vendor" in result.missing_fields
    assert "invoice_number" in result.missing_fields
    assert result.confidence == "LOW"


def test_parse_llm_json_handles_fences_and_malformed():
    fenced = """```json
    {
      "vendor": "Test Vendor",
      "invoice_number": "TV-1",
      "date": "2026-10-01",
      "line_items": [{"description": "Fee", "quantity": 1, "unit_price": "$50.00", "amount": "$50.00"}],
      "tax": null,
      "total": "$50.00"
    }
    ```"""
    parsed = parse_llm_json(fenced)
    assert parsed.vendor == "Test Vendor"
    assert parsed.tax == 0.0
    assert parsed.total == 50.0

    try:
        parse_llm_json("not json at all")
        assert False, "Expected ExtractionError"
    except ExtractionError:
        pass


def test_empty_file_and_missing_input_handled_gracefully():
    res = _request(
        "POST",
        "/api/extract",
        files={"file": ("empty.txt", io.BytesIO(b""), "text/plain")},
    )
    assert res.status_code == 400

    try:
        extract_invoice(text="   ")
        assert False, "Expected ExtractionError"
    except ExtractionError:
        pass


def test_export_csv_endpoint():
    payload = {
        "vendor": "Export Co",
        "invoice_number": "EXP 001",
        "date": "2026-12-12",
        "line_items": [
            {
                "description": "API Plan",
                "quantity": 2,
                "unit_price": 25.0,
                "amount": 50.0,
            }
        ],
        "tax": 5.0,
        "total": 55.0,
    }
    res = _request("POST", "/api/export-csv", json=payload)
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]
    lines = res.text.strip().splitlines()
    assert len(lines) == 2
    assert lines[0].startswith("vendor,invoice_number,date,item_description")
    assert "Export Co,EXP 001,2026-12-12,API Plan,2,25.00,50.00,5.00,55.00" in lines[1]
