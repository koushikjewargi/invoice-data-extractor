import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Download,
  Pencil,
  Plus,
  Trash2,
} from 'lucide-react';

const CONFIDENCE_STYLES = {
  HIGH: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  MEDIUM: 'border-amber-200 bg-amber-50 text-amber-800',
  LOW: 'border-red-200 bg-red-50 text-red-700',
};

export default function ReviewView({
  invoice,
  validation,
  sourceType,
  previewUrl,
  rawText,
  isEditing,
  onToggleEdit,
  onInvoiceChange,
  onExportCsv,
  exporting,
  onReset,
}) {
  const updateField = (field, value) => {
    onInvoiceChange({ ...invoice, [field]: value });
  };

  const updateLineItem = (index, field, value) => {
    const nextItems = invoice.line_items.map((item, idx) => {
      if (idx !== index) return item;
      return { ...item, [field]: value };
    });
    onInvoiceChange({ ...invoice, line_items: nextItems });
  };

  const addLineItem = () => {
    onInvoiceChange({
      ...invoice,
      line_items: [
        ...invoice.line_items,
        { description: '', quantity: 1, unit_price: 0, amount: 0 },
      ],
    });
  };

  const removeLineItem = (index) => {
    onInvoiceChange({
      ...invoice,
      line_items: invoice.line_items.filter((_, idx) => idx !== index),
    });
  };

  const hasWarnings =
    validation.has_mismatch || (validation.warnings && validation.warnings.length > 0);

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5 flex items-center justify-between">
        <button
          type="button"
          onClick={onReset}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="h-4 w-4" />
          New extraction
        </button>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={onToggleEdit}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-4 py-2 text-sm font-medium transition-colors ${
              isEditing
                ? 'border-slate-900 bg-slate-900 text-white hover:bg-slate-800'
                : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            <Pencil className="h-4 w-4" />
            {isEditing ? 'Done editing' : 'Edit fields'}
          </button>

          <button
            type="button"
            onClick={onExportCsv}
            disabled={exporting}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-slate-800 disabled:bg-slate-400"
          >
            <Download className="h-4 w-4" />
            {exporting ? 'Exporting...' : 'Export CSV'}
          </button>
        </div>
      </div>

      {/* Warning Banner */}
      {hasWarnings && (
        <div className="mb-5 flex items-start gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 text-amber-900">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div className="text-sm">
            <p className="font-semibold">Human review required</p>
            <ul className="mt-1 list-disc space-y-0.5 pl-4 text-amber-800">
              {validation.warnings.map((warn, i) => (
                <li key={i}>{warn}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* Side-by-Side Review Panels */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Panel: Original Document / Raw Text */}
        <div className="flex flex-col rounded-xl border border-slate-200 bg-white p-5 lg:col-span-5">
          <h3 className="mb-3 text-sm font-semibold text-slate-800">
            Source Document
          </h3>
          <div className="flex-1 overflow-hidden rounded-lg border border-slate-200 bg-slate-50">
            {sourceType === 'image' && previewUrl ? (
              <img
                src={previewUrl}
                alt="Uploaded invoice"
                className="max-h-[620px] w-full object-contain p-2"
              />
            ) : sourceType === 'pdf' && previewUrl ? (
              <iframe
                src={previewUrl}
                title="Uploaded PDF"
                className="h-[620px] w-full bg-white"
              />
            ) : (
              <pre className="max-h-[620px] overflow-auto whitespace-pre-wrap p-4 font-mono text-xs leading-relaxed text-slate-700">
                {rawText || 'No source text available.'}
              </pre>
            )}
          </div>
        </div>

        {/* Right Panel: Extracted Fields & Confidence Badge */}
        <div className="flex flex-col rounded-xl border border-slate-200 bg-white p-6 lg:col-span-7">
          <div className="mb-5 flex items-center justify-between border-b border-slate-100 pb-4">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Extracted Invoice Data
              </h3>
              <p className="mt-0.5 text-xs text-slate-500">
                Calculated sum: ${validation.calculated_total.toFixed(2)}
              </p>
            </div>

            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${
                CONFIDENCE_STYLES[validation.confidence] || CONFIDENCE_STYLES.MEDIUM
              }`}
            >
              {validation.confidence === 'HIGH' && (
                <CheckCircle2 className="h-3.5 w-3.5" />
              )}
              Confidence: {validation.confidence}
            </span>
          </div>

          {/* Header Fields */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="block text-xs font-medium text-slate-500">
                Vendor
              </label>
              {isEditing ? (
                <input
                  type="text"
                  value={invoice.vendor || ''}
                  onChange={(e) => updateField('vendor', e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-sm text-slate-900 focus:border-slate-500 focus:outline-none"
                />
              ) : (
                <p className="mt-1 text-sm font-medium text-slate-900">
                  {invoice.vendor || (
                    <span className="text-slate-400 italic">Missing</span>
                  )}
                </p>
              )}
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-500">
                Invoice num
              </label>
              {isEditing ? (
                <input
                  type="text"
                  value={invoice.invoice_number || ''}
                  onChange={(e) => updateField('invoice_number', e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-sm text-slate-900 focus:border-slate-500 focus:outline-none"
                />
              ) : (
                <p className="mt-1 text-sm font-medium text-slate-900">
                  {invoice.invoice_number || (
                    <span className="text-slate-400 italic">Missing</span>
                  )}
                </p>
              )}
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-500">
                Date (YYYY-MM-DD)
              </label>
              {isEditing ? (
                <input
                  type="text"
                  value={invoice.date || ''}
                  placeholder="YYYY-MM-DD"
                  onChange={(e) => updateField('date', e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-sm text-slate-900 focus:border-slate-500 focus:outline-none"
                />
              ) : (
                <p
                  className={`mt-1 text-sm font-medium ${
                    validation.date_valid ? 'text-slate-900' : 'text-amber-700'
                  }`}
                >
                  {invoice.date || (
                    <span className="text-slate-400 italic">Missing</span>
                  )}
                </p>
              )}
            </div>
          </div>

          {/* Line Items Table */}
          <div className="mt-6">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">
                Line items
              </span>
              {isEditing && (
                <button
                  type="button"
                  onClick={addLineItem}
                  className="inline-flex items-center gap-1 text-xs font-medium text-slate-700 hover:text-slate-900"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add item
                </button>
              )}
            </div>

            <div className="overflow-x-auto rounded-lg border border-slate-200">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50 text-xs font-medium text-slate-500">
                  <tr>
                    <th className="px-3 py-2.5">Description</th>
                    <th className="px-3 py-2.5 text-right">Qty</th>
                    <th className="px-3 py-2.5 text-right">Unit Price</th>
                    <th className="px-3 py-2.5 text-right">Amount</th>
                    {isEditing && <th className="w-9 px-2 py-2.5" />}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {invoice.line_items.length === 0 ? (
                    <tr>
                      <td
                        colSpan={isEditing ? 5 : 4}
                        className="px-3 py-4 text-center text-xs text-slate-400"
                      >
                        No line items
                      </td>
                    </tr>
                  ) : (
                    invoice.line_items.map((item, idx) => (
                      <tr key={idx}>
                        <td className="px-3 py-2 text-slate-800">
                          {isEditing ? (
                            <input
                              type="text"
                              value={item.description}
                              onChange={(e) =>
                                updateLineItem(idx, 'description', e.target.value)
                              }
                              className="w-full rounded border border-slate-300 px-2 py-1 text-sm focus:border-slate-500 focus:outline-none"
                            />
                          ) : (
                            item.description
                          )}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums text-slate-700">
                          {isEditing ? (
                            <input
                              type="number"
                              step="any"
                              value={item.quantity}
                              onChange={(e) =>
                                updateLineItem(
                                  idx,
                                  'quantity',
                                  parseFloat(e.target.value) || 0
                                )
                              }
                              className="w-20 rounded border border-slate-300 px-2 py-1 text-right text-sm focus:border-slate-500 focus:outline-none"
                            />
                          ) : (
                            item.quantity
                          )}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums text-slate-700">
                          {isEditing ? (
                            <input
                              type="number"
                              step="0.01"
                              value={item.unit_price}
                              onChange={(e) =>
                                updateLineItem(
                                  idx,
                                  'unit_price',
                                  parseFloat(e.target.value) || 0
                                )
                              }
                              className="w-24 rounded border border-slate-300 px-2 py-1 text-right text-sm focus:border-slate-500 focus:outline-none"
                            />
                          ) : (
                            `$${Number(item.unit_price).toFixed(2)}`
                          )}
                        </td>
                        <td className="px-3 py-2 text-right font-medium tabular-nums text-slate-900">
                          {isEditing ? (
                            <input
                              type="number"
                              step="0.01"
                              value={item.amount}
                              onChange={(e) =>
                                updateLineItem(
                                  idx,
                                  'amount',
                                  parseFloat(e.target.value) || 0
                                )
                              }
                              className="w-24 rounded border border-slate-300 px-2 py-1 text-right text-sm focus:border-slate-500 focus:outline-none"
                            />
                          ) : (
                            `$${Number(item.amount).toFixed(2)}`
                          )}
                        </td>
                        {isEditing && (
                          <td className="px-2 py-2 text-center">
                            <button
                              type="button"
                              onClick={() => removeLineItem(idx)}
                              className="text-slate-400 hover:text-red-600"
                              title="Remove row"
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          </td>
                        )}
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Totals Footer */}
          <div className="mt-6 flex flex-col items-end gap-2 border-t border-slate-100 pt-4 text-sm">
            <div className="flex w-56 items-center justify-between">
              <span className="text-slate-500">Tax</span>
              {isEditing ? (
                <input
                  type="number"
                  step="0.01"
                  value={invoice.tax}
                  onChange={(e) =>
                    updateField('tax', parseFloat(e.target.value) || 0)
                  }
                  className="w-28 rounded border border-slate-300 px-2 py-1 text-right text-sm focus:border-slate-500 focus:outline-none"
                />
              ) : (
                <span className="font-medium tabular-nums text-slate-800">
                  ${Number(invoice.tax).toFixed(2)}
                </span>
              )}
            </div>

            <div className="flex w-56 items-center justify-between text-base font-semibold text-slate-900">
              <span>Total</span>
              {isEditing ? (
                <input
                  type="number"
                  step="0.01"
                  value={invoice.total}
                  onChange={(e) =>
                    updateField('total', parseFloat(e.target.value) || 0)
                  }
                  className="w-28 rounded border border-slate-300 px-2 py-1 text-right text-base font-semibold focus:border-slate-500 focus:outline-none"
                />
              ) : (
                <span
                  className={`tabular-nums ${
                    validation.has_mismatch ? 'text-amber-700' : 'text-slate-900'
                  }`}
                >
                  ${Number(invoice.total).toFixed(2)}
                </span>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
