import { useRef, useState } from 'react';
import { FileText, Loader2, Upload, X } from 'lucide-react';

export default function InputView({
  file,
  onFileSelect,
  pastedText,
  onTextChange,
  onExtract,
  loading,
  error,
}) {
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef(null);

  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    const dropped = e.dataTransfer.files?.[0];
    if (dropped) {
      onFileSelect(dropped);
    }
  };

  const handleFileChange = (e) => {
    const chosen = e.target.files?.[0];
    if (chosen) {
      onFileSelect(chosen);
    }
  };

  const canExtract = Boolean(file || pastedText.trim()) && !loading;

  return (
    <div className="mx-auto max-w-5xl">
      <div className="mb-8 text-center">
        <h2 className="text-2xl font-semibold tracking-tight text-slate-900">
          Upload an invoice or paste raw text
        </h2>
        <p className="mt-2 text-sm text-slate-500">
          Supports PDF, PNG, JPG, or unstructured receipt text. Totals and dates
          are automatically audited.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        {/* Left Card: Drag-and-drop file uploader */}
        <div className="flex flex-col rounded-xl border border-slate-200 bg-white p-6">
          <div className="mb-3 flex items-center justify-between">
            <span className="text-sm font-medium text-slate-800">
              Document Upload
            </span>
            <span className="text-xs text-slate-400">PDF, PNG, JPG</span>
          </div>

          <div
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
            className={`flex flex-1 cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed p-8 text-center transition-colors ${
              isDragging
                ? 'border-slate-900 bg-slate-50'
                : 'border-slate-200 bg-slate-50/50 hover:border-slate-300 hover:bg-slate-50'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,.webp,.txt"
              onChange={handleFileChange}
              className="hidden"
            />

            {file ? (
              <div className="flex w-full max-w-xs flex-col items-center">
                <div className="flex h-11 w-11 items-center justify-center rounded-full bg-slate-100 text-slate-700">
                  <FileText className="h-5 w-5" />
                </div>
                <p className="mt-3 truncate max-w-full text-sm font-medium text-slate-900">
                  {file.name}
                </p>
                <p className="mt-0.5 text-xs text-slate-500">
                  {(file.size / 1024).toFixed(1)} KB
                </p>
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onFileSelect(null);
                    if (fileInputRef.current) fileInputRef.current.value = '';
                  }}
                  className="mt-3 inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
                >
                  <X className="h-3.5 w-3.5" />
                  Remove file
                </button>
              </div>
            ) : (
              <>
                <div className="flex h-11 w-11 items-center justify-center rounded-full bg-slate-100 text-slate-600">
                  <Upload className="h-5 w-5" />
                </div>
                <p className="mt-3 text-sm font-medium text-slate-700">
                  Drag and drop your file here
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  or click to browse from your computer
                </p>
              </>
            )}
          </div>
        </div>

        {/* Right Card: Raw pasted text */}
        <div className="flex flex-col rounded-xl border border-slate-200 bg-white p-6">
          <div className="mb-3 flex items-center justify-between">
            <span className="text-sm font-medium text-slate-800">
              Paste Invoice Text
            </span>
            {pastedText && (
              <button
                type="button"
                onClick={() => onTextChange('')}
                className="text-xs text-slate-500 hover:text-slate-800"
              >
                Clear
              </button>
            )}
          </div>

          <textarea
            value={pastedText}
            onChange={(e) => onTextChange(e.target.value)}
            placeholder={`Paste raw invoice or receipt text here...\n\nExample:\nACME Corp\nInvoice #INV-2026-041\nDate: 2026-11-18\nCloud Hosting  2 x $150.00 = $300.00\nTax: $24.00\nTotal: $324.00`}
            rows={10}
            className="w-full flex-1 resize-none rounded-lg border border-slate-200 bg-white p-3.5 text-sm text-slate-800 placeholder:text-slate-400 focus:border-slate-400 focus:outline-none"
          />
        </div>
      </div>

      {error && (
        <div className="mt-5 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mt-6 flex justify-center">
        <button
          type="button"
          onClick={onExtract}
          disabled={!canExtract}
          className="inline-flex min-w-[180px] items-center justify-center gap-2 rounded-lg bg-slate-900 px-6 py-3 text-sm font-medium text-white transition-colors hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          {loading ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Extracting...
            </>
          ) : (
            'Extract data'
          )}
        </button>
      </div>
    </div>
  );
}
