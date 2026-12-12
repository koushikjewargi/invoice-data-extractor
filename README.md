# Invoice & Receipt Data Extractor

A full-stack AI application that converts messy invoices and receipts (PDF, PNG/JPG images, or raw pasted text) into validated JSON, flags mathematical or formatting errors for human review, supports live inline editing, and exports clean CSV files.

## Architecture

```mermaid
flowchart LR
    A["Client UI (React + Vite + Tailwind)"] -->|POST /api/extract| B["FastAPI Backend"]
    B -->|PDF| C["pypdf Text Extractor"]
    B -->|Image| D["Pillow Image Loader"]
    B -->|Raw Text| E["Prompt Builder"]
    C --> F["LLM Provider (Gemini / OpenAI / Groq)"]
    D --> F
    E --> F
    F -->|Strict JSON| G["Pydantic v2 Schema Parser"]
    G --> H["Rule-Based Validator (Sum, Date, Missing Fields, Confidence)"]
    H -->|JSON + Validation Warnings| A
    A -->|POST /api/export-csv| I["CSV Exporter"]
    I -->|Download .csv| A
```

## Tech Stack Justification

- **Python + FastAPI:** High-throughput async web framework with automatic OpenAPI docs, clean multipart file handling, and native compatibility with Python's PDF, image, and LLM SDK ecosystems.
- **Pydantic v2:** Enforces strict runtime schema validation and type coercion (`LineItem`, `InvoiceData`) on LLM outputs so malformed or partial responses are caught before reaching the UI or CSV export.
- **pypdf & Pillow:** Lightweight, zero-system-dependency libraries for extracting text from digital PDFs and validating/normalizing uploaded images before multimodal inference.
- **Configurable LLM Layer (`google-genai`, `openai`, `groq`):** Decouples extraction from a single vendor via `LLM_PROVIDER` in `.env`, allowing instant switching between Gemini, OpenAI, and Groq models.
- **React (Vite) + Tailwind CSS:** Fast build tooling and utility-first styling for a clean, distraction-free, two-stage review workflow with live client-side recalculation during inline edits.

## Project Structure

```text
.
├── backend/
│   ├── main.py          # FastAPI routes (/api/health, /api/extract, /api/validate, /api/export-csv)
│   ├── extractor.py     # PDF/image/text ingestion & configurable LLM JSON extraction
│   ├── validator.py     # Sum check, ISO date check, missing-field audit, confidence scoring
│   └── schemas.py       # Pydantic v2 data models
├── frontend/            # React + Vite + Tailwind CSS two-stage UI
├── samples/             # 15 varied invoice/receipt samples across 4 layouts
├── tests/               # Pytest suite for validator, parser, and API endpoints
├── ground_truth.json    # Expected structured outputs & mismatch flags for samples
├── evaluate.py          # Accuracy & mismatch detection evaluation script
├── Dockerfile           # Container image for backend deployment
├── render.yaml          # Render deployment blueprint
└── vercel.json          # Vercel frontend deployment config
```

## Setup Instructions

### 1. Configure Environment Variables

Copy `.env.example` to `.env` and fill in your API key:

```bash
cp .env.example .env
```

Edit `.env`:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_actual_api_key_here
```

*(You can also set `LLM_PROVIDER=openai` with `OPENAI_API_KEY` or `LLM_PROVIDER=groq` with `GROQ_API_KEY`.)*

### 2. Run the Backend

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

### 3. Run the Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests to `http://localhost:8000`.

### 4. Run Unit Tests

```bash
pytest -v
```

## Accuracy Evaluation (`evaluate.py`)

The `samples/` directory contains **15 varied invoices** across 4 layouts (`standard_b2b`, `restaurant_receipt`, `freelance_invoice`, `messy_unstructured`), including **4 invoices with deliberately erroneous totals** (`03`, `07`, `10`, `14`) to benchmark mismatch detection.

Run the full end-to-end extraction evaluation (requires a valid API key in `.env`):

```bash
python evaluate.py
```

Run an offline validation-only check against `ground_truth.json` (no API key required):

```bash
python evaluate.py --validate-only
```

### Measured Field-Level Accuracy Across Layouts (`gemini-3.5-flash-lite`)

| Layout | Samples | Overall Field Accuracy | Mismatch Detection |
| --- | :---: | :---: | :---: |
| Standard B2B | 4 | 100.0% (24/24) | 1 / 1 |
| Restaurant Receipt | 4 | 100.0% (24/24) | 1 / 1 |
| Freelance Invoice | 4 | 95.8% (23/24) | 1 / 1 |
| Messy / Unstructured | 3 | 100.0% (18/18) | 1 / 1 |
| **Total** | **15** | **98.9% (89/90)** | **4 / 4 (0 false positives)** |

Per-field accuracy across all 15 samples:
- `vendor`: **93.3%** (14/15)
- `invoice_number`: **100.0%** (15/15)
- `date`: **100.0%** (15/15)
- `line_items_count`: **100.0%** (15/15)
- `tax`: **100.0%** (15/15)
- `total`: **100.0%** (15/15)
