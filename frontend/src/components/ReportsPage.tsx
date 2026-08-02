import { useState } from 'react';
import { FileText, Download, RefreshCw, CheckCircle } from 'lucide-react';
import { apiClient } from '../api/client';
import { useAppStore } from '../store/appStore';
import toast from 'react-hot-toast';

export function ReportsPage() {
  const { currentSession } = useAppStore();
  const [report, setReport] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);

  const loadReport = async () => {
    if (!currentSession) { toast.error('Run a scan first'); return; }
    setLoading(true);
    try {
      const res = await apiClient.getReport(currentSession.id);
      setReport(res.data);
      toast.success('Report loaded');
    } catch { toast.error('Failed to load report'); }
    finally { setLoading(false); }
  };

  const downloadJSON = () => {
    if (!report) return;
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `recovery-report-session${currentSession?.id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="flex-1 overflow-auto p-6">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-white">Reports</h1>
          <p className="text-slate-400 text-sm mt-1">Session scan, recovery, and analysis reports</p>
        </div>
        <div className="flex gap-2">
          {report && (
            <button onClick={downloadJSON} className="btn-secondary flex items-center gap-2">
              <Download size={14} />
              Export JSON
            </button>
          )}
          <button onClick={loadReport} disabled={loading} className="btn-primary flex items-center gap-2">
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            {loading ? 'Loading…' : 'Load Report'}
          </button>
        </div>
      </div>

      {!currentSession ? (
        <div className="card text-center py-16">
          <FileText size={36} className="mx-auto text-slate-500 mb-3" />
          <p className="text-slate-300 font-medium">No session available</p>
          <p className="text-slate-500 text-sm">Run a scan to generate a report.</p>
        </div>
      ) : !report ? (
        <div className="card text-center py-16">
          <FileText size={36} className="mx-auto text-slate-500 mb-3" />
          <p className="text-slate-300 font-medium">Click "Load Report" to fetch</p>
          <p className="text-slate-500 text-sm">Session #{currentSession.id}</p>
        </div>
      ) : (
        <div className="space-y-4">
          {/* Scan report */}
          {(report as any).scan && (
            <div className="card">
              <h3 className="text-sm font-semibold text-slate-300 mb-3 flex items-center gap-2">
                <CheckCircle size={14} className="text-brand-400" />
                Scan Summary
              </h3>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                {[
                  ['Files Found', (report as any).scan.total_files],
                  ['Total Size', `${(report as any).scan.total_size_mb ?? 0} MB`],
                  ['Session Type', (report as any).scan.session_type],
                  ['Tier', `Tier ${(report as any).scan.tier}`],
                  ['Status', (report as any).scan.status],
                  ['Started', (report as any).scan.started_at?.slice(0,19) ?? '—'],
                  ['Completed', (report as any).scan.completed_at?.slice(0,19) ?? '—'],
                  ['Device', (report as any).scan.device_serial],
                ].map(([label, val]) => (
                  <div key={label as string} className="bg-surface-DEFAULT rounded-lg p-2">
                    <p className="text-slate-500">{label}</p>
                    <p className="text-slate-200 font-medium mt-0.5">{val ?? '—'}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Recovery report */}
          {(report as any).recovery && (
            <div className="card">
              <h3 className="text-sm font-semibold text-slate-300 mb-3">Recovery Summary</h3>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                {[
                  ['Attempted', (report as any).recovery.total_attempted],
                  ['Successful', (report as any).recovery.successful],
                  ['Failed', (report as any).recovery.failed],
                  ['Verified', (report as any).recovery.verified],
                  ['Success Rate', `${(report as any).recovery.success_rate ?? 0}%`],
                ].map(([label, val]) => (
                  <div key={label as string} className="bg-surface-DEFAULT rounded-lg p-2">
                    <p className="text-slate-500">{label}</p>
                    <p className="text-slate-200 font-medium mt-0.5">{val ?? '—'}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Analysis report */}
          {(report as any).analysis && !(report as any).analysis.error && (
            <div className="card">
              <h3 className="text-sm font-semibold text-slate-300 mb-3">Analysis Summary</h3>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                {[
                  ['Health Score', `${(report as any).analysis.health_score ?? 0}/100`],
                  ['Duplicates', (report as any).analysis.duplicate_count],
                  ['Large Files', (report as any).analysis.large_file_count],
                ].map(([label, val]) => (
                  <div key={label as string} className="bg-surface-DEFAULT rounded-lg p-2">
                    <p className="text-slate-500">{label}</p>
                    <p className="text-slate-200 font-medium mt-0.5">{val ?? '—'}</p>
                  </div>
                ))}
              </div>
              {(report as any).analysis.recommendations?.length > 0 && (
                <div className="mt-3">
                  <p className="text-xs text-slate-500 uppercase tracking-wider mb-2">Recommendations</p>
                  <ul className="space-y-1">
                    {(report as any).analysis.recommendations.map((r: string, i: number) => (
                      <li key={i} className="text-xs text-slate-300 flex items-start gap-2">
                        <CheckCircle size={11} className="text-brand-400 mt-0.5 flex-shrink-0" />
                        {r}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {/* Raw JSON viewer */}
          <div className="card">
            <h3 className="text-xs font-medium text-slate-500 uppercase tracking-wider mb-2">Raw JSON</h3>
            <pre className="text-xs font-mono text-slate-400 overflow-auto max-h-64 bg-surface-DEFAULT rounded-lg p-3">
              {JSON.stringify(report, null, 2)}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
