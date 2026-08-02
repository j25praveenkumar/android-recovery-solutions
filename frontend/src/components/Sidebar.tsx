import {
  Smartphone, Search, FolderOpen, BarChart2,
  Settings, FileText, Wifi, WifiOff, ShieldCheck
} from 'lucide-react';
import { useAppStore } from '../store/appStore';

const navItems = [
  { id: 'devices',  label: 'Devices',   icon: Smartphone },
  { id: 'scan',     label: 'Scan',      icon: Search },
  { id: 'files',    label: 'Files',     icon: FolderOpen },
  { id: 'analysis', label: 'Analysis',  icon: BarChart2 },
  { id: 'recovery', label: 'Recovery',  icon: ShieldCheck },
  { id: 'reports',  label: 'Reports',   icon: FileText },
  { id: 'settings', label: 'Settings',  icon: Settings },
];

export function Sidebar() {
  const { activeTab, setActiveTab, backendOnline } = useAppStore();

  return (
    <aside className="w-56 flex-shrink-0 bg-surface-card border-r border-surface-border flex flex-col">
      {/* Logo */}
      <div className="px-5 py-5 border-b border-surface-border">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-brand-600 flex items-center justify-center">
            <Smartphone size={16} className="text-white" />
          </div>
          <div>
            <p className="text-sm font-semibold text-white leading-tight">Android</p>
            <p className="text-xs text-slate-400 leading-tight">Recovery Solutions</p>
          </div>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 px-3 py-4 space-y-1">
        {navItems.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setActiveTab(id)}
            className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
              activeTab === id
                ? 'bg-brand-600 text-white'
                : 'text-slate-400 hover:text-slate-200 hover:bg-surface-hover'
            }`}
          >
            <Icon size={16} />
            {label}
          </button>
        ))}
      </nav>

      {/* Status */}
      <div className="px-4 py-3 border-t border-surface-border">
        <div className="flex items-center gap-2">
          {backendOnline ? (
            <>
              <Wifi size={14} className="text-green-400" />
              <span className="text-xs text-green-400">Backend online</span>
            </>
          ) : (
            <>
              <WifiOff size={14} className="text-red-400" />
              <span className="text-xs text-red-400">Backend offline</span>
            </>
          )}
        </div>
        <p className="text-xs text-slate-600 mt-1">v1.0.0 · 100% Offline</p>
      </div>
    </aside>
  );
}
