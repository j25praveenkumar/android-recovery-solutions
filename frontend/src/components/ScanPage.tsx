import { useState } from 'react';
import {
  Zap, Shield, AlertTriangle, PlayCircle,
  CheckCircle, Loader2, Info
} from 'lucide-react';
import { apiClient } from '../api/client';
import { useAppStore } from '../store/appStore';
import toast from 'react-hot-toast';

const TIER_COLORS: Record<number, string> = {
  1: 'border-yellow-700 bg-yellow-900/10',
  2: 'border-blue-700 bg-blue-900/10',
  3: 'border-green-700 bg-green-900/10',
};

const TIER_ICONS: Record<number, React.ReactNode> = {
  1: <Zap size={18} className="text-yellow-400" />,
  2: <Shield size={18} className="text-blue-400" />,
  3: <Shield size={18} className="text-green-400" />,
};

export function ScanPage() {
  const {
    selectedDevice, currentSession, setCurrentSession,
    scanProgress, setScanProgress, isScanning, setIsScanning,
    setFiles, setActiveTab
  } = useAppStore();

  const [scanType, setScanType] = useState<'quick' | 'deep'>('quick');
  const [_pollInterval, setPollInterval] = useState<ReturnType<typeof setInterval> | null>(null);

  const startScan = async () => {
    if (!selectedDevice) {
      toast.error('Select a device first');
      return;
    }
    if (scanType === 'deep' && selectedDevice.tier < 3) {
      toast.error('Deep scan requires root access (Tier 3)');
      return;
    }

    setIsScanning(true);
    setScanProgress(null);
    setFiles([]);
    try {
      const res = scanType === 'quick'
        ? await apiClient.startQuickScan(selectedDevice.serial)
        : await apiClient.startDeepScan(selectedDevice.serial);

      const { session_id } = res.data;
      toast.success(`${scanType === 'quick' ? 'Quick' : 'Deep'} scan started (session ${session_id})`);

      // Poll status every 2s
      const interval = setInterval(async () => {
        try {
          const statusRes = await apiClient.getScanStatus(session_id);
          setCurrentSession(statusRes.data);

          if (statusRes.data.status === 'completed') {
            clearInterval(interval);
            setPollInterval(null);
            setIsScanning(false);
            toast.success(`Scan complete — ${statusRes.data.total_files} files found`);
            // Load files
            const filesRes = await apiClient.getScanFiles(session_id);
            setFiles(filesRes.data.files);
            setActiveTab('files');
          } else if (statusRes.data.status === 'failed') {
            clearInterval(interval);
            setPollInterval(null);
            setIsScanning(false);
            toast.error('Scan failed. Check logs for details.');
          }
        } catch {
          // ignore transient errors
        }
      }, 2000);
      setPollInterval(interval);
    } catch (err: any) {
      setIsScanning(false);
      const msg = err?.response?.data?.detail ?? 'Scan failed to start';
      toast.error(msg);
    }
  };

  const tier = selectedDevice?.tier ?? 1;

  return (
    <div className="flex-1 overflow-auto p-6">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-white">Scan Device</h1>
        <p className="text-slate-400 text-sm mt-1">
          Choose a scan type based on your device's capability tier
        </p>
      </div>

      {!selectedDevice ? (
        <div className="card text-center py-16">
          <AlertTriangle size={32} className="mx-auto text-yellow-400 mb-3" />
          <p className="text-slate-300 font-medium">No device selected</p>
          <p className="text-slate-500 text-sm mt-1">Go to the Devices tab and select a device first.</p>
        </div>
      ) : (
        <>
          {/* Selected device */}
          <div className={`card mb-6 ${TIER_COLORS[tier]}`}>
            <div className="flex items-center gap-3">
              {TIER_ICONS[tier]}
              <div>
                <p className="text-white font-semibold">{selectedDevice.model}</p>
                <p className="text-slate-400 text-xs">{selectedDevice.tier_description}</p>
              </div>
            </div>
          </div>

          {/* Scan type selector */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
            {/* Quick Scan */}
            <button
              onClick={() => setScanType('quick')}
              className={`card text-left transition-all hover:border-brand-500 ${
                scanType === 'quick' ? 'border-brand-500 ring-1 ring-brand-500' : ''
              }`}
            >
              <div className="flex items-center gap-3 mb-3">
                <div className="w-9 h-9 rounded-lg bg-brand-900/60 border border-brand-700 flex items-center justify-center">
                  <Zap size={18} className="text-brand-400" />
                </div>
                <div>
                  <p className="font-semibold text-white">Quick Scan</p>
                  <p className="text-xs text-slate-400">Tier 1/2 · No root required</p>
                </div>
                {scanType === 'quick' && (
                  <CheckCircle size={16} className="ml-auto text-brand-400" />
                )}
              </div>
              <p className="text-sm text-slate-400">
                Scans DCIM, Pictures, Downloads, Documents, Music, Movies, Trash,
                and accessible cache folders. Fast and safe on any device.
              </p>
              <div className="mt-3 flex flex-wrap gap-1">
                {['DCIM', 'Pictures', 'Downloads', 'Documents', 'Music', 'Trash'].map(p => (
                  <span key={p} className="text-xs bg-surface-DEFAULT text-slate-400 px-2 py-0.5 rounded-full">{p}</span>
                ))}
              </div>
            </button>

            {/* Deep Scan */}
            <button
              onClick={() => setScanType('deep')}
              disabled={tier < 3}
              className={`card text-left transition-all ${
                tier < 3 ? 'opacity-50 cursor-not-allowed' : 'hover:border-green-600'
              } ${scanType === 'deep' ? 'border-green-600 ring-1 ring-green-600' : ''}`}
            >
              <div className="flex items-center gap-3 mb-3">
                <div className="w-9 h-9 rounded-lg bg-green-900/40 border border-green-800 flex items-center justify-center">
                  <Shield size={18} className="text-green-400" />
                </div>
                <div>
                  <p className="font-semibold text-white">Deep Scan</p>
                  <p className="text-xs text-slate-400">Tier 3 · Root required</p>
                </div>
                {scanType === 'deep' && (
                  <CheckCircle size={16} className="ml-auto text-green-400" />
                )}
              </div>
              <p className="text-sm text-slate-400">
                Full filesystem scan including /data/data, private app directories,
                and ext4 journal. Maximises recovery potential.
              </p>
              {tier < 3 && (
                <div className="mt-3 flex items-center gap-2 text-yellow-400 text-xs">
                  <AlertTriangle size={13} />
                  Root access required — not available on this device
                </div>
              )}
            </button>
          </div>

          {/* Info box */}
          <div className="card border-slate-700 bg-slate-900/20 mb-6">
            <div className="flex gap-3">
              <Info size={16} className="text-slate-400 flex-shrink-0 mt-0.5" />
              <p className="text-xs text-slate-400 leading-relaxed">
                <strong className="text-slate-300">Recovery probability scores</strong> are estimates based on file
                headers, sizes, and metadata — not guarantees. Tier 1/2 results are scored on
                a 0–100 scale (Excellent / Good / Partial / Poor). Modern Android encryption and
                TRIM mean deleted internal-storage files <em>cannot</em> be recovered without root.
              </p>
            </div>
          </div>

          {/* Start button */}
          <button
            onClick={startScan}
            disabled={isScanning}
            className="btn-primary flex items-center gap-2 text-base px-6 py-3"
          >
            {isScanning ? (
              <Loader2 size={18} className="animate-spin" />
            ) : (
              <PlayCircle size={18} />
            )}
            {isScanning ? 'Scanning…' : `Start ${scanType === 'quick' ? 'Quick' : 'Deep'} Scan`}
          </button>

          {/* Progress */}
          {isScanning && (
            <div className="card mt-6">
              <div className="flex items-center gap-3 mb-3">
                <Loader2 size={16} className="animate-spin text-brand-400" />
                <p className="text-slate-300 font-medium text-sm">Scan in progress…</p>
              </div>
              {scanProgress && (
                <>
                  <div className="h-2 bg-surface-DEFAULT rounded-full overflow-hidden mb-2">
                    <div
                      className="h-full bg-brand-500 rounded-full transition-all"
                      style={{
                        width: scanProgress.total > 0
                          ? `${Math.round((scanProgress.current / scanProgress.total) * 100)}%`
                          : '30%'
                      }}
                    />
                  </div>
                  <p className="text-xs text-slate-500 font-mono truncate">
                    {scanProgress.currentPath || 'Scanning…'}
                  </p>
                </>
              )}
              {currentSession && (
                <p className="text-xs text-slate-500 mt-2">
                  Session #{currentSession.id} · {currentSession.status}
                </p>
              )}
            </div>
          )}

          {/* Completed */}
          {currentSession?.status === 'completed' && !isScanning && (
            <div className="card mt-6 border-green-700 bg-green-900/10">
              <div className="flex items-center gap-3">
                <CheckCircle size={18} className="text-green-400" />
                <div>
                  <p className="text-green-300 font-medium text-sm">Scan completed</p>
                  <p className="text-green-500 text-xs mt-0.5">
                    {currentSession.total_files} files found · Navigate to Files tab to review
                  </p>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
