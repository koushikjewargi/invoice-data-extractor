import csv
import io
import os
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from backend.extractor import ExtractionError, extract_invoice
from backend.schemas import ExtractResponse, InvoiceData, ValidationResult
from backend.validator import validate_invoice

load_dotenv()

app = FastAPI(
    title="Invoice & Receipt Data Extractor API",
    version="1.0.0",
    description="Extracts structured JSON from invoices/receipts, validates totals, and exports CSV.",
)

cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/extract", response_model=ExtractResponse)
async def extract_endpoint(
    file: Optional[UploadFile] = File(default=None),
    text: Optional[str] = Form(default=None),
) -> ExtractResponse:
    """Extract structured invoice data from an uploaded PDF/image or pasted text."""
    file_bytes: Optional[bytes] = None
    filename: Optional[str] = None
    content_type: Optional[str] = None

    if file is not None:
        file_bytes = await file.read()
        filename = file.filename
        content_type = file.content_type
        if len(file_bytes) == 0 and not (text and text.strip()):
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        invoice, raw_text, source_type, provider = extract_invoice(
            text=text,
            file_bytes=file_bytes,
            filename=filename,
            content_type=content_type,
        )
    except ExtractionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail=f"Upstream extraction error: {exc}"
        ) from exc

    validation = validate_invoice(invoice)
    return ExtractResponse(
        invoice=invoice,
        validation=validation,
        raw_text=raw_text,
        source_type=source_type,  # type: ignore[arg-type]
        provider=provider,
    )


@app.post("/api/validate", response_model=ValidationResult)
def validate_endpoint(invoice: InvoiceData) -> ValidationResult:
    """Re-run rule-based validation after user edits."""
    return validate_invoice(invoice)


@app.post("/api/export-csv")
def export_csv_endpoint(invoice: InvoiceData) -> StreamingResponse:
    """Convert validated/edited InvoiceData into a downloadable CSV file."""
    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(
        [
            "vendor",
            "invoice_number",
            "date",
            "item_description",
            "quantity",
            "unit_price",
            "item_amount",
            "tax",
            "total",
        ]
    )

    if invoice.line_items:
        for item in invoice.line_items:
            writer.writerow(
                [
                    invoice.vendor or "",
                    invoice.invoice_number or "",
                    invoice.date or "",
                    item.description,
                    f"{item.quantity:g}",
                    f"{item.unit_price:.2f}",
                    f"{item.amount:.2f}",
                    f"{invoice.tax:.2f}",
                    f"{invoice.total:.2f}",
                ]
            )
    else:
        writer.writerow(
            [
                invoice.vendor or "",
                invoice.invoice_number or "",
                invoice.date or "",
                "",
                "0",
                "0.00",
                "0.00",
                f"{invoice.tax:.2f}",
                f"{invoice.total:.2f}",
            ]
        )

    output.seek(0)
    safe_inv = (invoice.invoice_number or "invoice").replace(" ", "_")
    filename = f"{safe_inv}.csv"

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
