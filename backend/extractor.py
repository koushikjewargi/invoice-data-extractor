import base64
import io
import json
import os
import re
from typing import Optional, Tuple

from dotenv import load_dotenv
from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError
from pypdf import PdfReader

from backend.schemas import InvoiceData

load_dotenv()

DEFAULT_MODELS = {
    "gemini": "gemini-3.5-flash-lite",
    "openai": "gpt-4o-mini",
    "groq": "llama-3.3-70b-versatile",
}

SYSTEM_PROMPT = """You are a precision financial document data extractor.
Extract structured data from the provided invoice or receipt and return ONLY valid JSON matching this exact schema:

{
  "vendor": string | null,
  "invoice_number": string | null,
  "date": "YYYY-MM-DD" | null,
  "line_items": [
    {
      "description": string,
      "quantity": number,
      "unit_price": number,
      "amount": number
    }
  ],
  "tax": number,
  "total": number
}

Strict rules:
1. Return ONLY raw JSON. Do not include markdown fences, explanations, or extra text.
2. Convert dates to ISO format YYYY-MM-DD when possible; otherwise null.
3. All numeric fields (quantity, unit_price, amount, tax, total) must be plain numbers without currency symbols or commas.
4. If tax is not listed or is zero, set "tax": 0.0.
5. If a line item only shows a total amount and no explicit quantity/unit_price, set quantity to 1.0 and unit_price equal to amount.
6. CRITICAL: Do NOT correct or recalculate arithmetic errors on the document. Extract the exact line item amounts, tax, and total exactly as printed on the invoice so downstream validation can audit them.
"""


class ExtractionError(Exception):
    """Raised when document parsing or LLM extraction fails."""


def get_provider_config() -> Tuple[str, str]:
    """Return (provider, model) from environment variables."""
    provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    if provider not in DEFAULT_MODELS:
        raise ExtractionError(
            f"Unsupported LLM_PROVIDER '{provider}'. Choose from: gemini, openai, groq."
        )
    model = os.getenv("LLM_MODEL", "").strip() or DEFAULT_MODELS[provider]
    return provider, model


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract text from all pages of a PDF byte payload."""
    if not file_bytes:
        raise ExtractionError("Uploaded PDF file is empty.")
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
    except Exception as exc:
        raise ExtractionError(f"Failed to read PDF file: {exc}") from exc

    pages_text = []
    for page in reader.pages:
        page_text = page.extract_text() or ""
        if page_text.strip():
            pages_text.append(page_text.strip())

    combined = "\n\n".join(pages_text).strip()
    if not combined:
        raise ExtractionError(
            "No extractable text found in PDF. If this is a scanned PDF, upload it as PNG or JPG."
        )
    return combined


def load_pil_image(file_bytes: bytes) -> Tuple[Image.Image, str]:
    """Validate and load image bytes into a PIL Image and return (image, mime_type)."""
    if not file_bytes:
        raise ExtractionError("Uploaded image file is empty.")
    try:
        img = Image.open(io.BytesIO(file_bytes))
        img.verify()
        img = Image.open(io.BytesIO(file_bytes))
    except (UnidentifiedImageError, Exception) as exc:
        raise ExtractionError(f"Invalid or corrupted image file: {exc}") from exc

    fmt = (img.format or "PNG").upper()
    mime_map = {
        "PNG": "image/png",
        "JPEG": "image/jpeg",
        "JPG": "image/jpeg",
        "WEBP": "image/webp",
    }
    mime_type = mime_map.get(fmt, "image/png")
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGB")
    return img, mime_type


def parse_llm_json(raw_output: str) -> InvoiceData:
    """Parse and validate LLM JSON output into InvoiceData."""
    if not raw_output or not raw_output.strip():
        raise ExtractionError("LLM returned an empty response.")

    cleaned = raw_output.strip()
    # Strip markdown code fences if present
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    # Fallback: slice from first '{' to last '}'
    if not cleaned.startswith("{"):
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]

    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ExtractionError(f"Malformed JSON from LLM: {exc}") from exc

    if not isinstance(payload, dict):
        raise ExtractionError("LLM JSON output must be a JSON object.")

    try:
        return InvoiceData.model_validate(payload)
    except ValidationError as exc:
        raise ExtractionError(f"LLM output failed schema validation: {exc}") from exc


def _call_gemini(
    model: str,
    text_content: Optional[str] = None,
    image: Optional[Image.Image] = None,
) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        raise ExtractionError(
            "GEMINI_API_KEY is missing. Set it in your .env file."
        )

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    contents: list[object] = []
    if image is not None:
        contents.append("Extract invoice data from this image.")
        contents.append(image)
    elif text_content is not None:
        contents.append(f"Extract invoice data from this document:\n\n{text_content}")

    response = client.models.generate_content(
        model=model,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.0,
            response_mime_type="application/json",
        ),
    )
    return response.text or ""


def _call_openai(
    model: str,
    text_content: Optional[str] = None,
    image_bytes: Optional[bytes] = None,
    mime_type: str = "image/png",
) -> str:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key or api_key == "your_openai_api_key_here":
        raise ExtractionError(
            "OPENAI_API_KEY is missing. Set it in your .env file."
        )

    from openai import OpenAI

    client = OpenAI(api_key=api_key)
    if image_bytes is not None:
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        user_content: object = [
            {"type": "text", "text": "Extract invoice data from this image."},
            {
                "type": "image_url",
                "image_url": {"url": f"data:{mime_type};base64,{b64}"},
            },
        ]
    else:
        user_content = f"Extract invoice data from this document:\n\n{text_content}"

    response = client.chat.completions.create(
        model=model,
        temperature=0.0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
    )
    return response.choices[0].message.content or ""


def _call_groq(
    model: str,
    text_content: Optional[str] = None,
    image_bytes: Optional[bytes] = None,
    mime_type: str = "image/png",
) -> str:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ExtractionError(
            "GROQ_API_KEY is missing. Set it in your .env file."
        )

    from groq import Groq

    client = Groq(api_key=api_key)
    if image_bytes is not None:
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        user_content: object = [
            {"type": "text", "text": "Extract invoice data from this image."},
            {
                "type": "image_url",
                "image_url": {"url": f"data:{mime_type};base64,{b64}"},
            },
        ]
    else:
        user_content = f"Extract invoice data from this document:\n\n{text_content}"

    response = client.chat.completions.create(
        model=model,
        temperature=0.0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
    )
    return response.choices[0].message.content or ""


def extract_invoice(
    *,
    text: Optional[str] = None,
    file_bytes: Optional[bytes] = None,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
) -> Tuple[InvoiceData, Optional[str], str, str]:
    """
    Extract structured InvoiceData from pasted text, PDF, or image.

    Returns:
        (invoice_data, raw_text, source_type, provider_label)
    """
    provider, model = get_provider_config()
    provider_label = f"{provider}:{model}"

    if file_bytes is not None and len(file_bytes) > 0:
        ext = (os.path.splitext(filename or "")[1] or "").lower()
        ctype = (content_type or "").lower()

        is_pdf = ext == ".pdf" or "pdf" in ctype
        is_image = ext in {".png", ".jpg", ".jpeg", ".webp"} or ctype.startswith("image/")
        is_txt = ext == ".txt" or ctype == "text/plain"

        if is_pdf:
            extracted_text = extract_text_from_pdf(file_bytes)
            raw_llm = _dispatch_llm(provider, model, text_content=extracted_text)
            return parse_llm_json(raw_llm), extracted_text, "pdf", provider_label

        if is_image:
            pil_image, mime_type = load_pil_image(file_bytes)
            raw_llm = _dispatch_llm(
                provider,
                model,
                image=pil_image,
                image_bytes=file_bytes,
                mime_type=mime_type,
            )
            return parse_llm_json(raw_llm), None, "image", provider_label

        if is_txt:
            decoded = file_bytes.decode("utf-8", errors="replace").strip()
            if not decoded:
                raise ExtractionError("Uploaded text file is empty.")
            raw_llm = _dispatch_llm(provider, model, text_content=decoded)
            return parse_llm_json(raw_llm), decoded, "text", provider_label

        raise ExtractionError(
            f"Unsupported file type '{ext or content_type}'. Upload PDF, PNG, JPG, or TXT."
        )

    if text is not None and text.strip():
        cleaned_text = text.strip()
        raw_llm = _dispatch_llm(provider, model, text_content=cleaned_text)
        return parse_llm_json(raw_llm), cleaned_text, "text", provider_label

    raise ExtractionError("Please upload a file (PDF/PNG/JPG) or paste invoice text.")


def _dispatch_llm(
    provider: str,
    model: str,
    *,
    text_content: Optional[str] = None,
    image: Optional[Image.Image] = None,
    image_bytes: Optional[bytes] = None,
    mime_type: str = "image/png",
) -> str:
    if provider == "gemini":
        return _call_gemini(model, text_content=text_content, image=image)
    if provider == "openai":
        return _call_openai(
            model,
            text_content=text_content,
            image_bytes=image_bytes,
            mime_type=mime_type,
        )
    if provider == "groq":
        return _call_groq(
            model,
            text_content=text_content,
            image_bytes=image_bytes,
            mime_type=mime_type,
        )
    raise ExtractionError(f"Unsupported provider: {provider}")
