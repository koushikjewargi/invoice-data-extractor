const DATE_REGEX = /^\d{4}-\d{2}-\d{2}$/;

export function isValidIsoDate(dateStr) {
  if (!dateStr || !DATE_REGEX.test(dateStr)) return false;
  const [year, month, day] = dateStr.split('-').map(Number);
  const parsed = new Date(Date.UTC(year, month - 1, day));
  return (
    parsed.getUTCFullYear() === year &&
    parsed.getUTCMonth() === month - 1 &&
    parsed.getUTCDate() === day
  );
}

/**
 * Mirrors backend/validator.py for instant live recalculation during inline editing.
 */
export function validateInvoiceClient(invoice) {
  const warnings = [];
  const missingFields = [];

  if (!invoice.vendor || !String(invoice.vendor).trim()) {
    missingFields.push('vendor');
  }
  if (!invoice.invoice_number || !String(invoice.invoice_number).trim()) {
    missingFields.push('invoice_number');
  }
  if (!invoice.date || !String(invoice.date).trim()) {
    missingFields.push('date');
  }
  const totalNum = Number(invoice.total) || 0;
  if (totalNum <= 0) {
    missingFields.push('total');
  }

  if (missingFields.length > 0) {
    warnings.push(`Missing required field(s): ${missingFields.join(', ')}.`);
  }

  let dateValid = true;
  if (invoice.date && !isValidIsoDate(String(invoice.date).trim())) {
    dateValid = false;
    warnings.push(
      `Invalid date format '${invoice.date}'. Expected YYYY-MM-DD.`
    );
  }

  const lineItems = Array.isArray(invoice.line_items) ? invoice.line_items : [];
  if (lineItems.length === 0) {
    warnings.push('No line items were extracted.');
  }

  const itemsSum = lineItems.reduce(
    (acc, item) => acc + (Number(item.amount) || 0),
    0
  );
  const taxNum = Number(invoice.tax) || 0;
  const calculatedTotal = Math.round((itemsSum + taxNum) * 100) / 100;
  const reportedTotal = Math.round(totalNum * 100) / 100;

  const hasMismatch = Math.abs(calculatedTotal - reportedTotal) > 0.01;
  let mismatchMessage = null;
  if (hasMismatch) {
    mismatchMessage = `Mismatch: line items plus tax = ${calculatedTotal.toFixed(
      2
    )}, total reads ${reportedTotal.toFixed(
      2
    )}. Flagged for human review before export.`;
    warnings.push(mismatchMessage);
  }

  let confidence = 'HIGH';
  if (
    missingFields.length >= 2 ||
    lineItems.length === 0 ||
    (hasMismatch && (missingFields.length >= 1 || !dateValid))
  ) {
    confidence = 'LOW';
  } else if (hasMismatch || !dateValid || missingFields.length === 1) {
    confidence = 'MEDIUM';
  }

  return {
    has_mismatch: hasMismatch,
    calculated_total: calculatedTotal,
    mismatch_message: mismatchMessage,
    date_valid: dateValid,
    missing_fields: missingFields,
    warnings,
    confidence,
  };
}

export function buildCsvLocally(invoice) {
  const escapeCell = (val) => {
    const str = String(val ?? '');
    if (str.includes(',') || str.includes('"') || str.includes('\n')) {
      return `"${str.replace(/"/g, '""')}"`;
    }
    return str;
  };

  const headers = [
    'vendor',
    'invoice_number',
    'date',
    'item_description',
    'quantity',
    'unit_price',
    'item_amount',
    'tax',
    'total',
  ];

  const rows = [headers.join(',')];
  const items = invoice.line_items?.length ? invoice.line_items : [null];

  for (const item of items) {
    const row = [
      invoice.vendor || '',
      invoice.invoice_number || '',
      invoice.date || '',
      item ? item.description : '',
      item ? String(Number(item.quantity) || 0) : '0',
      item ? (Number(item.unit_price) || 0).toFixed(2) : '0.00',
      item ? (Number(item.amount) || 0).toFixed(2) : '0.00',
      (Number(invoice.tax) || 0).toFixed(2),
      (Number(invoice.total) || 0).toFixed(2),
    ];
    rows.push(row.map(escapeCell).join(','));
  }

  return rows.join('\n');
}
