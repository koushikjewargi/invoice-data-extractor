from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class LineItem(BaseModel):
    """Single line item extracted from an invoice or receipt."""

    description: str = Field(..., description="Item or service description")
    quantity: float = Field(default=1.0, description="Quantity of items")
    unit_price: float = Field(default=0.0, description="Price per unit")
    amount: float = Field(default=0.0, description="Line total amount")

    @field_validator("quantity", "unit_price", "amount", mode="before")
    @classmethod
    def coerce_float(cls, value: object) -> float:
        if value is None or value == "":
            return 0.0
        if isinstance(value, str):
            cleaned = value.replace("$", "").replace(",", "").strip()
            return float(cleaned) if cleaned else 0.0
        return float(value)


class InvoiceData(BaseModel):
    """Structured invoice/receipt payload matching the LLM extraction schema."""

    vendor: Optional[str] = None
    invoice_number: Optional[str] = None
    date: Optional[str] = None
    line_items: List[LineItem] = Field(default_factory=list)
    tax: float = 0.0
    total: float = 0.0

    @field_validator("vendor", "invoice_number", "date", mode="before")
    @classmethod
    def normalize_optional_str(cls, value: object) -> Optional[str]:
        if value is None:
            return None
        text = str(value).strip()
        return text if text else None

    @field_validator("tax", "total", mode="before")
    @classmethod
    def coerce_money(cls, value: object) -> float:
        if value is None or value == "":
            return 0.0
        if isinstance(value, str):
            cleaned = value.replace("$", "").replace(",", "").strip()
            return float(cleaned) if cleaned else 0.0
        return float(value)


ConfidenceLevel = Literal["HIGH", "MEDIUM", "LOW"]


class ValidationResult(BaseModel):
    """Rule-based validation output for an extracted invoice."""

    has_mismatch: bool = False
    calculated_total: float = 0.0
    mismatch_message: Optional[str] = None
    date_valid: bool = True
    missing_fields: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    confidence: ConfidenceLevel = "HIGH"


class ExtractResponse(BaseModel):
    """API response for POST /api/extract."""

    invoice: InvoiceData
    validation: ValidationResult
    raw_text: Optional[str] = None
    source_type: Literal["text", "pdf", "image"]
    provider: str
