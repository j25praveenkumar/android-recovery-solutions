import React, { useEffect } from 'react';
import {
  BarChart2, HardDrive, Copy, Trash2,
  TrendingUp, CheckCircle, RefreshCw
} from 'lucide-react';
import {
  PieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis,
  Tooltip, ResponsiveContainer
} from 'recharts';
import { apiClient } from '../api/client';
import { useAppStore } from '../store/appStore';
import toast from 'react-hot-toast';

function formatBytes(b: number) {
  if (!b || b < 0) return '0 B';
  const k = 1024;
  const s = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(b) / Math.log(k));
  return `${parseFloat((b / Math.pow(k, i)).toFixed(1))} ${s[i]}`;
}

const COLORS = ['#6366f1', '#818cf8', '#a5b4fc', '#4338ca', '#c7d2fe', '#e0e7ff', '#3730a3'];

function HealthGauge({ score }: { score: number }) {
  const color = score >= 70 ? '#4ade80' : score >= 40 ? '#facc15' : '#f87171';
  return (
    <div className="flex flex-col items-center">
      <div className="relative w-32 h-32">
        <svg viewBox="0 0 36 36" className="w-full h-full -rotate-90">
          <circle cx="18" cy="18" r="15.9" fill="none" stroke="#1a1a2e" strokeWidth="3.8" />
          <circle
            cx="18" cy="18" r="15.9" fill="none"
            stroke={color} strokeWidth="3.8"
            strokeDasharray={`${score} ${100 - score}`}
            strokeLinecap="round"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-2xl font-bold text-white">{score}</span>
          <span className="text-xs text-slate-400">/ 100</span>
        </div>
      </div>
      <p className="text-sm font-medium mt-2" style={{ color }}>
        {score >= 70 ? 'Healthy' : score >= 40 ? 'Fair' : 'Poor'}
      </p>
    </div>
  );
}

export function AnalysisPage() {
  const { currentSession, analysisReport, setAnalysisReport } = useAppStore();
  const [loading, setLoading] = React.useState(false);

  const loadAnalysis = async () => {
    if (!currentSession) {
      toast.error('Run a scan first');
      return;
    }
    setLoading(true);
    try {
      const res = await apiClient.getAnalysis(currentSession.id);
      setAnalysisReport(res.data);
    } catch {
      toast.error('Analysis not available for this session yet');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (currentSession && !analysisReport) loadAnalysis();
  }, [currentSession]);

  if (!analysisReport) {
    return (
      <div className="flex-1 overflow-auto p-6">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-bold text-white">Storage Analysis</h1>
            <p className="text-slate-400 text-sm mt-1">Intelligent, offline rule-based analysis</p>
          </div>
          <button onClick={loadAnalysis} disabled={loading} className="btn-primary flex items-center gap-2">
            <RefreshCw size={15} className={loading ? 'animate-spin' : ''} />
            Load Analysis
          </button>
        </div>
        {!currentSession ? (
          <div className="card text-center py-16">
            <BarChart2 size={36} className="mx-auto text-slate-500 mb-3" />
            <p className="text-slate-300 font-medium">No scan session yet</p>
            <p className="text-slate-500 text-sm">Run a scan to see the analysis.</p>
          </div>
        ) : (
          <div className="card text-center py-16">
            <RefreshCw size={36} className={`mx-auto text-brand-400 mb-3 ${loading ? 'animate-spin' : ''}`} />
            <p className="text-slate-300 font-medium">{loading ? 'Loading analysis…' : 'Analysis not loaded'}</p>
          </div>
        )}
      </div>
    );
  }

  const categoryData = Object.entries(analysisReport.category_breakdown).map(([name, value]) => ({
    name, value,
  }));

  const storageData = [
    { name: 'Used', value: analysisReport.used_storage },
    { name: 'Free', value: (analysisReport.total_storage - analysisReport.used_storage) },
  ];

  return (
    <div className="flex-1 overflow-auto p-6">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-white">Storage Analysis</h1>
          <p className="text-slate-400 text-sm mt-1">Session #{analysisReport.session_id}</p>
        </div>
        <button onClick={loadAnalysis} disabled={loading} className="btn-secondary flex items-center gap-2">
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
          Refresh
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4 mb-6">
        {/* Health score */}
        <div className="card flex flex-col items-center">
          <p className="text-slate-400 text-xs uppercase tracking-wider mb-3">Storage Health</p>
          <HealthGauge score={analysisReport.health_score} />
        </div>

        {/* Stat cards */}
        <div className="card">
          <div className="flex items-center gap-2 mb-2">
            <HardDrive size={16} className="text-brand-400" />
            <p className="text-slate-400 text-sm">Total Storage</p>
          </div>
          <p className="text-2xl font-bold text-white">{formatBytes(analysisReport.total_storage)}</p>
          <p className="text-xs text-slate-500 mt-1">{formatBytes(analysisReport.used_storage)} used</p>
        </div>
        <div className="card">
          <div className="flex items-center gap-2 mb-2">
            <Copy size={16} className="text-orange-400" />
            <p className="text-slate-400 text-sm">Duplicates</p>
          </div>
          <p className="text-2xl font-bold text-white">{analysisReport.duplicate_count}</p>
          <p className="text-xs text-slate-500 mt-1">files</p>
        </div>
        <div className="card">
          <div className="flex items-center gap-2 mb-2">
            <Trash2 size={16} className="text-red-400" />
            <p className="text-slate-400 text-sm">Junk Files</p>
          </div>
          <p className="text-2xl font-bold text-white">{formatBytes(analysisReport.junk_size)}</p>
          <p className="text-xs text-slate-500 mt-1">temp/cache/logs</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-6">
        {/* Category pie */}
        <div className="card">
          <h3 className="text-sm font-medium text-slate-300 mb-4">Files by Category</h3>
          {categoryData.length > 0 ? (
            <ResponsiveContainer width="100%" height={220}>
              <PieChart>
                <Pie data={categoryData} cx="50%" cy="50%" outerRadius={80} dataKey="value" label={({ name, value }) => `${name} (${value})`}>
                  {categoryData.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                </Pie>
                <Tooltip formatter={(v) => `${v} files`} contentStyle={{ background: '#1a1a2e', border: '1px solid #2a2a45', borderRadius: 8 }} />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="text-center text-slate-500 py-12">No data</div>
          )}
        </div>

        {/* Storage bar */}
        <div className="card">
          <h3 className="text-sm font-medium text-slate-300 mb-4">Storage Usage</h3>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={storageData}>
              <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 12 }} />
              <YAxis tickFormatter={(v) => formatBytes(v)} tick={{ fill: '#94a3b8', fontSize: 11 }} width={70} />
              <Tooltip formatter={(v: number) => formatBytes(v)} contentStyle={{ background: '#1a1a2e', border: '1px solid #2a2a45', borderRadius: 8 }} />
              <Bar dataKey="value" fill="#6366f1" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Recommendations */}
      {analysisReport.recommendations.length > 0 && (
        <div className="card">
          <h3 className="text-sm font-medium text-slate-300 mb-3 flex items-center gap-2">
            <TrendingUp size={15} className="text-brand-400" />
            Recommendations
          </h3>
          <ul className="space-y-2">
            {analysisReport.recommendations.map((r, i) => (
              <li key={i} className="flex items-start gap-3">
                <CheckCircle size={14} className="text-brand-400 mt-0.5 flex-shrink-0" />
                <p className="text-slate-300 text-sm">{r}</p>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
