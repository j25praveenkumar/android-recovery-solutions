import { useState } from 'react';
import {
  ShieldCheck, FolderOpen, Loader2,
  CheckCircle, AlertTriangle, FileCheck
} from 'lucide-react';
import { apiClient } from '../api/client';
import { useAppStore } from '../store/appStore';
import toast from 'react-hot-toast';

function formatBytes(b: number) {
  if (!b) return '0 B';
  const k = 1024; const s = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(b) / Math.log(k));
  return `${parseFloat((b / Math.pow(k, i)).toFixed(1))} ${s[i]}`;
}

export function RecoveryPage() {
  const {
    selectedDevice, selectedFiles, files,
    isRecovering, setIsRecovering,
    recoveryProgress, setRecoveryProgress,
    recoveryDestDir, setRecoveryDestDir,
    clearSelection, setActiveTab
  } = useAppStore();

  const [_pollInterval, setPollInterval] = useState<ReturnType<typeof setInterval> | null>(null);

  const selectedFileList = files.filter(f => selectedFiles.has(f.id));
  const totalSize = selectedFileList.reduce((acc, f) => acc + (f.size ?? 0), 0);

  const handleRecover = async () => {
    if (!selectedDevice) { toast.error('No device selected'); return; }
    if (selectedFiles.size === 0) { toast.error('No files selected'); return; }
    if (!recoveryDestDir.trim()) { toast.error('Set a destination folder'); return; }

    setIsRecovering(true);
    setRecoveryProgress(null);
    try {
      const res = await apiClient.startRecovery(
        selectedDevice.serial,
        Array.from(selectedFiles),
        recoveryDestDir
      );
      const { session_id } = res.data;
      toast.success(`Recovery started (session ${session_id})`);

      // Poll every 1.5s
      const interval = setInterval(async () => {
        try {
          const sr = await apiClient.getRecoveryStatus(session_id);
          const queue = sr.data.queue as any;
          setRecoveryProgress({
            sessionId: session_id,
            current: queue.done ?? 0,
            total: queue.total ?? selectedFiles.size,
            currentFile: '',
            status: queue.running ? 'running' : 'completed',
            success: queue.success_count,
            failed: queue.failed_count,
          });
          if (!queue.running) {
            clearInterval(interval);
            setPollInterval(null);
            setIsRecovering(false);
            toast.success(`Recovery complete: ${queue.success_count} files recovered`);
            clearSelection();
          }
        } catch { /* ignore */ }
      }, 1500);
      setPollInterval(interval);
    } catch (err: any) {
      setIsRecovering(false);
      toast.error(err?.response?.data?.detail ?? 'Recovery failed');
    }
  };

  return (
    <div className="flex-1 overflow-auto p-6">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-white">Recovery</h1>
        <p className="text-slate-400 text-sm mt-1">
          Recover selected files to your PC via ADB pull + SHA-256 verification
        </p>
      </div>

      {/* No device */}
      {!selectedDevice && (
        <div className="card text-center py-12 mb-6">
          <AlertTriangle size={28} className="mx-auto text-yellow-400 mb-2" />
          <p className="text-slate-300 font-medium">No device selected</p>
          <button onClick={() => setActiveTab('devices')} className="btn-primary mt-3">Select Device</button>
        </div>
      )}

      {/* No files */}
      {selectedFiles.size === 0 && (
        <div className="card text-center py-12 mb-6">
          <FileCheck size={28} className="mx-auto text-slate-500 mb-2" />
          <p className="text-slate-300 font-medium">No files selected</p>
          <p className="text-slate-500 text-sm mt-1">Go to the Files tab and select files to recover.</p>
          <button onClick={() => setActiveTab('files')} className="btn-primary mt-3">Select Files</button>
        </div>
      )}

      {selectedFiles.size > 0 && (
        <>
          {/* Summary */}
          <div className="card mb-6">
            <h3 className="text-sm font-medium text-slate-300 mb-3">Selected for Recovery</h3>
            <div className="grid grid-cols-3 gap-4 text-center">
              <div>
                <p className="text-2xl font-bold text-white">{selectedFiles.size}</p>
                <p className="text-xs text-slate-400">Files</p>
              </div>
              <div>
                <p className="text-2xl font-bold text-white">{formatBytes(totalSize)}</p>
                <p className="text-xs text-slate-400">Total size</p>
              </div>
              <div>
                <p className="text-2xl font-bold text-white">{selectedDevice?.model ?? '—'}</p>
                <p className="text-xs text-slate-400">Device</p>
              </div>
            </div>
          </div>

          {/* Selected files preview */}
          <div className="card mb-6 max-h-48 overflow-auto">
            <h3 className="text-xs font-medium text-slate-500 uppercase tracking-wider mb-2">Files to recover</h3>
            <ul className="space-y-1">
              {selectedFileList.slice(0, 50).map(f => (
                <li key={f.id} className="flex items-center gap-2 text-xs text-slate-400">
                  <CheckCircle size={11} className="text-brand-400 flex-shrink-0" />
                  <span className="truncate">{f.path}</span>
                  <span className="ml-auto text-slate-600 font-mono">{formatBytes(f.size)}</span>
                </li>
              ))}
              {selectedFileList.length > 50 && (
                <li className="text-xs text-slate-600">…and {selectedFileList.length - 50} more</li>
              )}
            </ul>
          </div>

          {/* Destination */}
          <div className="card mb-6">
            <label className="text-sm font-medium text-slate-300 mb-2 flex items-center gap-2">
              <FolderOpen size={15} className="text-brand-400" />
              Destination Folder
            </label>
            <input
              type="text"
              value={recoveryDestDir}
              onChange={e => setRecoveryDestDir(e.target.value)}
              placeholder="e.g. C:\Users\You\Desktop\Recovered"
              className="w-full px-3 py-2 bg-surface-DEFAULT border border-surface-border rounded-lg text-sm text-slate-300 placeholder-slate-600 focus:outline-none focus:border-brand-500 mt-2"
            />
            <p className="text-xs text-slate-500 mt-2">
              Folder will be created if it doesn't exist. Files are named after their originals.
            </p>
          </div>

          {/* Info */}
          <div className="card border-slate-700 bg-slate-900/20 mb-6">
            <p className="text-xs text-slate-400 leading-relaxed">
              Files are recovered using <code className="font-mono bg-black/30 px-1 rounded">adb pull</code>.
              Each file is verified with SHA-256 after transfer.
              Recovery scores shown are estimates — always verify recovered files manually.
            </p>
          </div>

          {/* Start button */}
          <button
            onClick={handleRecover}
            disabled={isRecovering || !recoveryDestDir.trim() || !selectedDevice}
            className="btn-primary flex items-center gap-2 text-base px-6 py-3"
          >
            {isRecovering ? <Loader2 size={18} className="animate-spin" /> : <ShieldCheck size={18} />}
            {isRecovering ? 'Recovering…' : `Recover ${selectedFiles.size} Files`}
          </button>

          {/* Progress */}
          {recoveryProgress && (
            <div className="card mt-6">
              <div className="flex items-center gap-3 mb-3">
                {recoveryProgress.status === 'completed'
                  ? <CheckCircle size={16} className="text-green-400" />
                  : <Loader2 size={16} className="animate-spin text-brand-400" />
                }
                <p className="text-slate-300 font-medium text-sm">
                  {recoveryProgress.status === 'completed' ? 'Recovery complete' : 'Recovery in progress…'}
                </p>
              </div>

              <div className="h-2 bg-surface-DEFAULT rounded-full overflow-hidden mb-3">
                <div
                  className="h-full bg-brand-500 rounded-full transition-all"
                  style={{
                    width: recoveryProgress.total > 0
                      ? `${Math.round((recoveryProgress.current / recoveryProgress.total) * 100)}%`
                      : '0%'
                  }}
                />
              </div>

              <div className="grid grid-cols-3 gap-3 text-center text-xs">
                <div className="bg-surface-DEFAULT rounded-lg p-2">
                  <p className="text-white font-bold">{recoveryProgress.current}</p>
                  <p className="text-slate-500">Processed</p>
                </div>
                <div className="bg-surface-DEFAULT rounded-lg p-2">
                  <p className="text-green-400 font-bold">{recoveryProgress.success ?? 0}</p>
                  <p className="text-slate-500">Recovered</p>
                </div>
                <div className="bg-surface-DEFAULT rounded-lg p-2">
                  <p className="text-red-400 font-bold">{recoveryProgress.failed ?? 0}</p>
                  <p className="text-slate-500">Failed</p>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
