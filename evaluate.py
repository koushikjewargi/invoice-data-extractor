import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict

from backend.extractor import ExtractionError, extract_invoice
from backend.schemas import InvoiceData
from backend.validator import validate_invoice

SAMPLES_DIR = Path("samples")
GROUND_TRUTH_PATH = Path("ground_truth.json")


def _norm_str(val: Any) -> str:
    return str(val or "").strip().lower()


def _float_eq(a: Any, b: Any, tol: float = 0.01) -> bool:
    try:
        return abs(float(a) - float(b)) <= tol
    except (TypeError, ValueError):
        return False


def compare_fields(predicted: InvoiceData, expected: Dict[str, Any]) -> Dict[str, bool]:
    """Compare extracted InvoiceData fields against ground truth."""
    return {
        "vendor": _norm_str(predicted.vendor) == _norm_str(expected.get("vendor")),
        "invoice_number": _norm_str(predicted.invoice_number)
        == _norm_str(expected.get("invoice_number")),
        "date": _norm_str(predicted.date) == _norm_str(expected.get("date")),
        "line_items_count": len(predicted.line_items)
        == len(expected.get("line_items", [])),
        "tax": _float_eq(predicted.tax, expected.get("tax", 0.0)),
        "total": _float_eq(predicted.total, expected.get("total", 0.0)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate Invoice & Receipt Data Extractor on 15 sample invoices."
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Skip LLM calls and run validator against ground_truth.json (offline check).",
    )
    args = parser.parse_args()

    if not GROUND_TRUTH_PATH.exists():
        print(f"Error: {GROUND_TRUTH_PATH} not found.", file=sys.stderr)
        return 1

    ground_truth = json.loads(GROUND_TRUTH_PATH.read_text(encoding="utf-8"))
    field_hits: Dict[str, int] = defaultdict(int)
    layout_hits: Dict[str, int] = defaultdict(int)
    layout_total: Dict[str, int] = defaultdict(int)

    total_samples = len(ground_truth)
    mismatch_expected_count = 0
    mismatch_detected_tp = 0
    mismatch_false_positives = 0

    print(f"Evaluating {total_samples} samples...\n")

    for filename, meta in ground_truth.items():
        sample_path = SAMPLES_DIR / filename
        if not sample_path.exists():
            print(f"[SKIP] Missing sample file: {sample_path}")
            continue

        layout = meta["layout"]
        expected_mismatch = bool(meta["expected_mismatch"])
        expected_data = meta["expected"]

        if args.validate_only:
            invoice = InvoiceData.model_validate(expected_data)
        else:
            try:
                file_bytes = sample_path.read_bytes()
                invoice, _, _, _ = extract_invoice(
                    file_bytes=file_bytes, filename=filename
                )
            except ExtractionError as exc:
                print(f"[ERROR] {filename}: {exc}")
                return 1

        validation = validate_invoice(invoice)
        results = compare_fields(invoice, expected_data)

        for field, ok in results.items():
            if ok:
                field_hits[field] += 1
            layout_total[layout] += 1
            if ok:
                layout_hits[layout] += 1

        if expected_mismatch:
            mismatch_expected_count += 1
            if validation.has_mismatch:
                mismatch_detected_tp += 1
        elif validation.has_mismatch:
            mismatch_false_positives += 1

        passed = sum(1 for v in results.values() if v)
        total_f = len(results)
        flag_str = "MISMATCH" if validation.has_mismatch else "OK"
        print(
            f"- {filename:<34} | {layout:<19} | {passed}/{total_f} fields | {flag_str} (expected={'MISMATCH' if expected_mismatch else 'OK'})"
        )

    print("\n=== Field-Level Accuracy ===")
    total_field_checks = 0
    total_field_correct = 0
    for field in ["vendor", "invoice_number", "date", "line_items_count", "tax", "total"]:
        hits = field_hits[field]
        pct = (hits / total_samples) * 100 if total_samples else 0.0
        total_field_checks += total_samples
        total_field_correct += hits
        print(f"  {field:<18}: {hits}/{total_samples} ({pct:.1f}%)")

    overall_pct = (
        (total_field_correct / total_field_checks) * 100 if total_field_checks else 0.0
    )
    print(f"\n  Overall Field Accuracy: {overall_pct:.1f}%")

    print("\n=== Accuracy by Layout ===")
    for layout, count in layout_total.items():
        pct = (layout_hits[layout] / count) * 100 if count else 0.0
        print(f"  {layout:<20}: {layout_hits[layout]}/{count} ({pct:.1f}%)")

    mismatch_rate = (
        (mismatch_detected_tp / mismatch_expected_count) * 100
        if mismatch_expected_count
        else 100.0
    )
    print("\n=== Mismatch Detection ===")
    print(
        f"  Mismatch Detection Rate : {mismatch_detected_tp}/{mismatch_expected_count} ({mismatch_rate:.1f}%)"
    )
    print(f"  False Positives         : {mismatch_false_positives}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
