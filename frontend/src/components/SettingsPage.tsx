import { useState, useEffect } from 'react';
import { Save, RefreshCw } from 'lucide-react';
import { apiClient } from '../api/client';
import toast from 'react-hot-toast';

export function SettingsPage() {
  const [settings, setSettings] = useState<Record<string, string>>({
    default_recovery_dir: 'C:\\Users\\Public\\Recovered',
    scan_max_depth: '8',
    preview_size: '200',
    log_level: 'info',
  });
  const [_loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    (async () => {
      setLoading(true);
      try {
        const res = await apiClient.getSettings();
        if (res.data && Object.keys(res.data).length > 0) {
          setSettings(prev => ({ ...prev, ...res.data as Record<string, string> }));
        }
      } catch { /* offline */ }
      finally { setLoading(false); }
    })();
  }, []);

  const save = async () => {
    setSaving(true);
    try {
      await apiClient.updateSettings(settings);
      toast.success('Settings saved');
    } catch { toast.error('Failed to save settings'); }
    finally { setSaving(false); }
  };

  const fields = [
    { key: 'default_recovery_dir', label: 'Default Recovery Directory', type: 'text', placeholder: 'C:\\Users\\Public\\Recovered' },
    { key: 'scan_max_depth', label: 'Scan Max Depth', type: 'number', placeholder: '8' },
    { key: 'preview_size', label: 'Thumbnail Size (px)', type: 'number', placeholder: '200' },
    { key: 'log_level', label: 'Log Level', type: 'select', options: ['debug', 'info', 'warning', 'error'] },
  ];

  return (
    <div className="flex-1 overflow-auto p-6">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-white">Settings</h1>
          <p className="text-slate-400 text-sm mt-1">App configuration — all settings are local</p>
        </div>
        <button onClick={save} disabled={saving} className="btn-primary flex items-center gap-2">
          {saving ? <RefreshCw size={14} className="animate-spin" /> : <Save size={14} />}
          {saving ? 'Saving…' : 'Save Settings'}
        </button>
      </div>

      <div className="max-w-xl space-y-4">
        {fields.map(field => (
          <div key={field.key} className="card">
            <label className="text-sm font-medium text-slate-300 block mb-2">{field.label}</label>
            {field.type === 'select' ? (
              <select
                value={settings[field.key] ?? ''}
                onChange={e => setSettings(s => ({ ...s, [field.key]: e.target.value }))}
                className="w-full px-3 py-2 bg-surface-DEFAULT border border-surface-border rounded-lg text-sm text-slate-300 focus:outline-none focus:border-brand-500"
              >
                {field.options?.map(o => <option key={o} value={o}>{o}</option>)}
              </select>
            ) : (
              <input
                type={field.type}
                value={settings[field.key] ?? ''}
                onChange={e => setSettings(s => ({ ...s, [field.key]: e.target.value }))}
                placeholder={field.placeholder}
                className="w-full px-3 py-2 bg-surface-DEFAULT border border-surface-border rounded-lg text-sm text-slate-300 placeholder-slate-600 focus:outline-none focus:border-brand-500"
              />
            )}
          </div>
        ))}

        {/* Version info */}
        <div className="card border-slate-700 bg-slate-900/20">
          <h3 className="text-xs font-medium text-slate-500 uppercase tracking-wider mb-2">About</h3>
          <p className="text-sm text-slate-300">Android Recovery Solutions <span className="text-slate-500">v1.0.0</span></p>
          <p className="text-xs text-slate-500 mt-1">100% Offline · Privacy First · No Cloud Dependency</p>
          <p className="text-xs text-slate-600 mt-1">Python 3.11 · FastAPI · React · Electron · Tailwind CSS</p>
        </div>
      </div>
    </div>
  );
}
