import { useState, useCallback } from 'react';
import {
  Smartphone, RefreshCw, Battery, HardDrive, Shield,
  CheckCircle, AlertCircle, ChevronRight
} from 'lucide-react';
import { apiClient, Device } from '../api/client';
import { useAppStore } from '../store/appStore';
import toast from 'react-hot-toast';

function formatBytes(bytes: number): string {
  if (!bytes) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
}

function TierBadge({ tier }: { tier: number }) {
  const colors: Record<number, string> = {
    1: 'bg-yellow-900/60 text-yellow-300 border-yellow-700',
    2: 'bg-blue-900/60 text-blue-300 border-blue-700',
    3: 'bg-green-900/60 text-green-300 border-green-700',
  };
  const labels: Record<number, string> = {
    1: 'Tier 1 — Basic',
    2: 'Tier 2 — Enhanced',
    3: 'Tier 3 — Root',
  };
  return (
    <span className={`badge border ${colors[tier] ?? 'bg-slate-800 text-slate-400'}`}>
      {labels[tier] ?? `Tier ${tier}`}
    </span>
  );
}

function DeviceCard({ device, selected, onClick }: {
  device: Device;
  selected: boolean;
  onClick: () => void;
}) {
  const usedPct = device.storage_total > 0
    ? Math.round((device.storage_used / device.storage_total) * 100)
    : 0;

  return (
    <div
      onClick={onClick}
      className={`card cursor-pointer transition-all hover:border-brand-500 ${
        selected ? 'border-brand-500 ring-1 ring-brand-500' : ''
      }`}
    >
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-brand-900/50 border border-brand-700 flex items-center justify-center">
            <Smartphone size={20} className="text-brand-400" />
          </div>
          <div>
            <p className="font-semibold text-white">{device.model}</p>
            <p className="text-xs text-slate-400">{device.manufacturer} · Android {device.android_version}</p>
          </div>
        </div>
        <ChevronRight size={16} className="text-slate-500 mt-1" />
      </div>

      <div className="mt-4 grid grid-cols-3 gap-3 text-center text-xs">
        <div className="bg-surface-DEFAULT rounded-lg p-2">
          <Battery size={14} className="mx-auto mb-1 text-green-400" />
          <p className="text-slate-300 font-medium">
            {device.battery_level >= 0 ? `${device.battery_level}%` : 'N/A'}
          </p>
          <p className="text-slate-500">Battery</p>
        </div>
        <div className="bg-surface-DEFAULT rounded-lg p-2">
          <HardDrive size={14} className="mx-auto mb-1 text-blue-400" />
          <p className="text-slate-300 font-medium">{formatBytes(device.storage_free)}</p>
          <p className="text-slate-500">Free</p>
        </div>
        <div className="bg-surface-DEFAULT rounded-lg p-2">
          <Shield size={14} className={`mx-auto mb-1 ${device.tier === 3 ? 'text-green-400' : 'text-yellow-400'}`} />
          <p className="text-slate-300 font-medium">{device.root_status === 'rooted' ? 'Root' : 'No Root'}</p>
          <p className="text-slate-500">Access</p>
        </div>
      </div>

      {/* Storage bar */}
      <div className="mt-3">
        <div className="flex justify-between text-xs text-slate-400 mb-1">
          <span>Storage used</span>
          <span>{usedPct}%</span>
        </div>
        <div className="h-1.5 bg-surface-DEFAULT rounded-full overflow-hidden">
          <div
            className={`h-full rounded-full transition-all ${
              usedPct > 90 ? 'bg-red-500' : usedPct > 70 ? 'bg-yellow-500' : 'bg-brand-500'
            }`}
            style={{ width: `${usedPct}%` }}
          />
        </div>
        <div className="flex justify-between text-xs text-slate-500 mt-1">
          <span>{formatBytes(device.storage_used)} used</span>
          <span>{formatBytes(device.storage_total)} total</span>
        </div>
      </div>

      {/* Tier badge */}
      <div className="mt-3 flex items-center gap-2">
        <TierBadge tier={device.tier} />
        <span className="text-xs text-slate-500 font-mono">{device.serial}</span>
      </div>

      {/* Tier description */}
      <p className="mt-2 text-xs text-slate-500 leading-relaxed line-clamp-2">
        {device.tier_description}
      </p>
    </div>
  );
}

export function DevicesPage() {
  const { devices, setDevices, selectedDevice, setSelectedDevice, backendOnline } = useAppStore();
  const [loading, setLoading] = useState(false);

  const loadDevices = useCallback(async () => {
    if (!backendOnline) {
      toast.error('Backend is offline. Start the backend server first.');
      return;
    }
    setLoading(true);
    try {
      const res = await apiClient.getDevices();
      setDevices(res.data.devices);
      if (res.data.devices.length === 0) {
        toast('No devices detected. Connect an Android device with USB debugging enabled.', { icon: '📱' });
      } else {
        toast.success(`Found ${res.data.devices.length} device(s)`);
      }
    } catch {
      toast.error('Failed to load devices. Is the backend running?');
    } finally {
      setLoading(false);
    }
  }, [backendOnline, setDevices]);

  return (
    <div className="flex-1 overflow-auto p-6">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-white">Connected Devices</h1>
          <p className="text-slate-400 text-sm mt-1">
            Detected via ADB · USB debugging required
          </p>
        </div>
        <button onClick={loadDevices} disabled={loading} className="btn-primary flex items-center gap-2">
          <RefreshCw size={15} className={loading ? 'animate-spin' : ''} />
          {loading ? 'Scanning…' : 'Scan for Devices'}
        </button>
      </div>

      {!backendOnline && (
        <div className="card border-yellow-700 bg-yellow-900/10 mb-6">
          <div className="flex items-center gap-3">
            <AlertCircle size={18} className="text-yellow-400" />
            <div>
              <p className="text-yellow-300 font-medium text-sm">Backend Offline</p>
              <p className="text-yellow-500 text-xs mt-0.5">
                Start the Python backend: <code className="font-mono bg-black/30 px-1 rounded">cd backend &amp;&amp; py -3.11 api_server.py</code>
              </p>
            </div>
          </div>
        </div>
      )}

      {devices.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-24 text-center">
          <div className="w-16 h-16 rounded-full bg-surface-card border border-surface-border flex items-center justify-center mb-4">
            <Smartphone size={28} className="text-slate-500" />
          </div>
          <p className="text-slate-300 font-medium">No devices found</p>
          <p className="text-slate-500 text-sm mt-1 max-w-xs">
            Connect an Android device via USB, enable USB debugging in Developer Options, then click "Scan for Devices".
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {devices.map((device) => (
            <DeviceCard
              key={device.serial}
              device={device}
              selected={selectedDevice?.serial === device.serial}
              onClick={() => setSelectedDevice(device)}
            />
          ))}
        </div>
      )}

      {selectedDevice && (
        <div className="mt-6 card border-brand-700 bg-brand-900/10">
          <div className="flex items-center gap-2 mb-2">
            <CheckCircle size={16} className="text-brand-400" />
            <p className="text-brand-300 font-medium text-sm">Device selected</p>
          </div>
          <p className="text-slate-300 text-sm">
            <span className="font-semibold">{selectedDevice.model}</span> is ready.
            Go to the <span className="text-brand-400">Scan</span> tab to start a recovery scan.
          </p>
        </div>
      )}
    </div>
  );
}
