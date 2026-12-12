import re
from datetime import datetime
from typing import List

from backend.schemas import ConfidenceLevel, InvoiceData, ValidationResult

DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def is_valid_iso_date(date_str: str) -> bool:
    """Return True if date_str strictly matches YYYY-MM-DD and is a real calendar date."""
    if not DATE_PATTERN.match(date_str):
        return False
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def validate_invoice(invoice: InvoiceData) -> ValidationResult:
    """Run deterministic sum, date, missing-field, and confidence checks on InvoiceData."""
    warnings: List[str] = []
    missing_fields: List[str] = []

    # 1. Missing required fields check
    if not invoice.vendor:
        missing_fields.append("vendor")
    if not invoice.invoice_number:
        missing_fields.append("invoice_number")
    if not invoice.date:
        missing_fields.append("date")
    if invoice.total is None or invoice.total <= 0:
        missing_fields.append("total")

    if missing_fields:
        warnings.append(
            f"Missing required field(s): {', '.join(missing_fields)}."
        )

    # 2. Date format check (only if date is present)
    date_valid = True
    if invoice.date and not is_valid_iso_date(invoice.date):
        date_valid = False
        warnings.append(
            f"Invalid date format '{invoice.date}'. Expected YYYY-MM-DD."
        )

    # 3. Line items presence check
    if not invoice.line_items:
        warnings.append("No line items were extracted.")

    # 4. Sum check
    calculated_total = round(
        sum(item.amount for item in invoice.line_items) + invoice.tax, 2
    )
    reported_total = round(invoice.total, 2)
    has_mismatch = abs(calculated_total - reported_total) > 0.01
    mismatch_message = None

    if has_mismatch:
        mismatch_message = (
            f"Mismatch: line items plus tax = {calculated_total:.2f}, "
            f"total reads {reported_total:.2f}. Flagged for human review before export."
        )
        warnings.append(mismatch_message)

    # 5. Confidence assignment
    confidence: ConfidenceLevel
    if (
        len(missing_fields) >= 2
        or not invoice.line_items
        or (has_mismatch and (len(missing_fields) >= 1 or not date_valid))
    ):
        confidence = "LOW"
    elif has_mismatch or not date_valid or len(missing_fields) == 1:
        confidence = "MEDIUM"
    else:
        confidence = "HIGH"

    return ValidationResult(
        has_mismatch=has_mismatch,
        calculated_total=calculated_total,
        mismatch_message=mismatch_message,
        date_valid=date_valid,
        missing_fields=missing_fields,
        warnings=warnings,
        confidence=confidence,
    )
