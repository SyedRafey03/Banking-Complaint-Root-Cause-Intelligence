import React, { useRef, useState } from 'react';
import { CheckCircle2, Download, Sparkles, Upload } from 'lucide-react';
import { api } from '../api/client';
import type { CsvUploadResult } from '../types';

interface CsvUploadTabProps {
  onAnalysisComplete: (firstClusterId?: number) => void;
}

export const CsvUploadTab: React.FC<CsvUploadTabProps> = ({ onAnalysisComplete }) => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [mode, setMode] = useState<'replace' | 'append'>('replace');
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CsvUploadResult | null>(null);

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setRunning(true);
    setError(null);
    try {
      const res = await api.uploadComplaintsFile(file, true, mode);
      setResult(res);
      onAnalysisComplete();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to process CSV file');
    } finally {
      setRunning(false);
    }
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    const dropped = e.dataTransfer.files?.[0];
    if (dropped) {
      setFile(dropped);
      setError(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="bg-white border border-[#E6E4DC] rounded-xl p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-bold text-[#1C1B18]">Upload banking complaints</h2>
            <p className="text-xs text-[#75726A] mt-0.5">
              Cluster issues, identify root causes and get recommended corrective actions. CSV or
              JSON.
            </p>
          </div>
          <button
            type="button"
            onClick={() => api.downloadSampleCsv()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white hover:bg-[#FAF9F6] border border-[#E6E4DC] text-xs font-medium text-[#1C1B18]"
          >
            <Download className="w-3.5 h-3.5 text-[#5E5C54]" /> Sample CSV
          </button>
        </div>

        <form onSubmit={handleAnalyze} className="space-y-4">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
            className={`border border-dashed rounded-xl p-10 text-center space-y-3 transition-colors ${
              dragging
                ? 'border-[#1E5B45] bg-[#EAF4EE]/40'
                : 'border-[#D8D4C8] bg-[#FAF9F6]/70'
            }`}
          >
            <div className="w-10 h-10 rounded-lg bg-[#E4F0E9] flex items-center justify-center mx-auto">
              <Upload className="w-4 h-4 text-[#1E5B45]" />
            </div>

            <div className="space-y-1">
              <div className="font-serif text-lg font-semibold text-[#1C1B18]">
                Drag and drop your complaints file
              </div>
              <p className="text-xs text-[#75726A]">or choose a file from your computer</p>
            </div>

            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,.json"
              onChange={(e) => {
                setFile(e.target.files?.[0] || null);
                setError(null);
              }}
              className="hidden"
            />

            <div className="pt-1">
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="px-4 py-2 rounded-lg bg-[#1E5B45] hover:bg-[#174836] text-xs font-semibold text-white transition-colors"
              >
                Choose file
              </button>
            </div>

            <div className="flex flex-wrap items-center justify-center gap-1.5 pt-2 text-[11px]">
              <span className="text-[#75726A]">Columns:</span>
              <span className="px-2 py-0.5 rounded bg-[#E4F0E9] text-[#1E5B45] font-mono font-medium">
                raw_text · required
              </span>
              <span className="px-2 py-0.5 rounded bg-[#EFECE4] text-[#5E5C54] font-mono">
                channel
              </span>
              <span className="px-2 py-0.5 rounded bg-[#EFECE4] text-[#5E5C54] font-mono">
                product_line
              </span>
              <span className="px-2 py-0.5 rounded bg-[#EFECE4] text-[#5E5C54] font-mono">
                region
              </span>
            </div>

            {file ? (
              <div className="text-xs font-semibold text-[#1E5B45] pt-1">
                Selected: {file.name} ({Math.max(1, Math.round(file.size / 1024))} KB)
              </div>
            ) : (
              <div className="text-[11px] text-[#8E8B82]">
                No file chosen. Use raw_text or complaint_text for the narrative.
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <label
              className={`p-3.5 rounded-xl border cursor-pointer transition-colors ${
                mode === 'replace'
                  ? 'bg-[#F2F7F4] border-[#1E5B45] text-[#1C1B18]'
                  : 'bg-white border-[#E6E4DC] text-[#5E5C54]'
              }`}
            >
              <div className="flex items-start gap-2.5">
                <input
                  type="radio"
                  name="csvMode"
                  checked={mode === 'replace'}
                  onChange={() => setMode('replace')}
                  className="mt-0.5 accent-[#1E5B45]"
                />
                <div>
                  <div className="font-semibold text-[#1C1B18]">
                    Analyze this CSV only (replace)
                  </div>
                  <p className="text-[11px] text-[#75726A] mt-0.5">
                    Clusters and recommends corrective actions strictly for this file.
                  </p>
                </div>
              </div>
            </label>

            <label
              className={`p-3.5 rounded-xl border cursor-pointer transition-colors ${
                mode === 'append'
                  ? 'bg-[#F2F7F4] border-[#1E5B45] text-[#1C1B18]'
                  : 'bg-white border-[#E6E4DC] text-[#5E5C54]'
              }`}
            >
              <div className="flex items-start gap-2.5">
                <input
                  type="radio"
                  name="csvMode"
                  checked={mode === 'append'}
                  onChange={() => setMode('append')}
                  className="mt-0.5 accent-[#1E5B45]"
                />
                <div>
                  <div className="font-semibold text-[#1C1B18]">
                    Merge with existing data (append)
                  </div>
                  <p className="text-[11px] text-[#75726A] mt-0.5">
                    Adds these rows to the database and re-clusters everything together.
                  </p>
                </div>
              </div>
            </label>
          </div>

          {error && (
            <div className="p-3 rounded-lg bg-[#FBECE6] border border-[#F0C8B8] text-xs text-[#A54120]">
              {error}
            </div>
          )}

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={!file || running}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-[#1E5B45] hover:bg-[#174836] disabled:opacity-45 text-xs font-semibold text-white transition-colors"
            >
              {running && <Sparkles className="w-3.5 h-3.5 animate-spin" />}
              {running ? 'Analyzing CSV...' : 'Upload & analyze'}
            </button>
          </div>
        </form>
      </div>

      {result && (
        <div className="bg-white border border-[#E6E4DC] rounded-xl p-6 space-y-4">
          <div className="p-4 rounded-xl bg-[#EAF4EE] border border-[#C6E2D1] flex items-start gap-3">
            <CheckCircle2 className="w-5 h-5 text-[#1E5B45] shrink-0 mt-0.5" />
            <div className="text-xs text-[#1C1B18]">
              <div className="font-bold text-sm text-[#1E5B45]">
                Analysis Complete — {result.filename}
              </div>
              <div className="mt-1 text-[#5E5C54]">
                Processed <strong>{result.ingestion.inserted_count}</strong> complaints → found{' '}
                <strong>{result.pipeline?.clusters_discovered ?? 0}</strong> clusters,{' '}
                <strong>{result.pipeline?.root_causes_generated ?? 0}</strong> root causes, and{' '}
                <strong>{result.pipeline?.actions_recommended ?? 0}</strong> recommended corrective
                actions.
              </div>
            </div>
          </div>

          <div className="space-y-2.5">
            {result.discovered_clusters.map((c) => (
              <div
                key={c.id}
                className="border border-[#E6E4DC] rounded-xl p-4 flex flex-wrap items-center justify-between gap-3 hover:bg-[#FAF9F6]"
              >
                <div className="space-y-1 max-w-2xl">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[11px] px-2 py-0.5 rounded-full bg-[#EAF4EE] text-[#1E5B43] font-semibold">
                      {c.cluster_code}
                    </span>
                    <span className="text-sm font-bold text-[#1C1B18]">{c.title}</span>
                  </div>
                  {c.hypothesis_title && (
                    <div className="text-xs text-[#5E5C54]">
                      <span className="font-semibold text-[#1C1B18]">Root Cause:</span>{' '}
                      {c.hypothesis_title}
                    </div>
                  )}
                  <div className="text-[11px] text-[#75726A]">
                    {c.complaint_count} complaints · {c.product_line} · {c.actions_count}{' '}
                    corrective actions
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => onAnalysisComplete(c.id)}
                  className="px-3.5 py-1.5 rounded-lg bg-[#1E5B45] hover:bg-[#174836] text-xs font-semibold text-white"
                >
                  View Root Cause
                </button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
