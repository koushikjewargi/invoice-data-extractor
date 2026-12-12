import { useEffect, useState } from 'react';
import InputView from './components/InputView';
import ReviewView from './components/ReviewView';
import { buildCsvLocally, validateInvoiceClient } from './utils/validation';

const API_BASE = import.meta.env.VITE_API_URL || '';

export default function App() {
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [pastedText, setPastedText] = useState('');

  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState(null);

  const [result, setResult] = useState(null);
  const [invoice, setInvoice] = useState(null);
  const [validation, setValidation] = useState(null);
  const [isEditing, setIsEditing] = useState(false);

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const handleExtract = async () => {
    setError(null);
    setLoading(true);

    try {
      const formData = new FormData();
      if (file) {
        formData.append('file', file);
      } else if (pastedText.trim()) {
        formData.append('text', pastedText.trim());
      }

      const res = await fetch(`${API_BASE}/api/extract`, {
        method: 'POST',
        body: formData,
      });

      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || `Extraction failed (${res.status})`);
      }

      setResult(data);
      setInvoice(data.invoice);
      setValidation(data.validation);
      setIsEditing(false);
    } catch (err) {
      setError(err.message || 'Failed to extract invoice data.');
    } finally {
      setLoading(false);
    }
  };

  const handleInvoiceChange = (updatedInvoice) => {
    setInvoice(updatedInvoice);
    setValidation(validateInvoiceClient(updatedInvoice));
  };

  const handleExportCsv = async () => {
    if (!invoice) return;
    setExporting(true);
    const filename = `${(invoice.invoice_number || 'invoice').replace(/\s+/g, '_')}.csv`;

    try {
      const res = await fetch(`${API_BASE}/api/export-csv`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(invoice),
      });

      if (!res.ok) {
        throw new Error('Backend CSV export failed');
      }

      const blob = await res.blob();
      triggerDownload(blob, filename);
    } catch {
      // Fallback to client-side CSV generation if backend is unreachable
      const csvText = buildCsvLocally(invoice);
      const blob = new Blob([csvText], { type: 'text/csv;charset=utf-8;' });
      triggerDownload(blob, filename);
    } finally {
      setExporting(false);
    }
  };

  const triggerDownload = (blob, filename) => {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  const handleReset = () => {
    setResult(null);
    setInvoice(null);
    setValidation(null);
    setIsEditing(false);
    setError(null);
  };

  return (
    <div className="min-h-screen bg-white text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-xs font-bold text-white">
              IE
            </div>
            <h1 className="text-base font-semibold tracking-tight text-slate-900">
              Invoice &amp; Receipt Data Extractor
            </h1>
          </div>
          {result?.provider && (
            <span className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-500">
              {result.provider}
            </span>
          )}
        </div>
      </header>

      <main className="px-6 py-10">
        {result && invoice && validation ? (
          <ReviewView
            invoice={invoice}
            validation={validation}
            sourceType={result.source_type}
            previewUrl={previewUrl}
            rawText={result.raw_text || pastedText}
            isEditing={isEditing}
            onToggleEdit={() => setIsEditing((prev) => !prev)}
            onInvoiceChange={handleInvoiceChange}
            onExportCsv={handleExportCsv}
            exporting={exporting}
            onReset={handleReset}
          />
        ) : (
          <InputView
            file={file}
            onFileSelect={setFile}
            pastedText={pastedText}
            onTextChange={setPastedText}
            onExtract={handleExtract}
            loading={loading}
            error={error}
          />
        )}
      </main>
    </div>
  );
}
