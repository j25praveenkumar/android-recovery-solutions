import { useState, useMemo, useCallback, useRef, useEffect } from 'react';
import {
  FolderOpen, CheckSquare, Square, Image as ImageIcon,
  Video, Music, FileText, Archive, Package, File,
  AlertCircle, Search, ChevronDown, Trash2, HardDrive,
  ShieldCheck, Info
} from 'lucide-react';
import { useAppStore } from '../store/appStore';
import { ScannedFile } from '../api/client';

const PAGE_SIZE = 100;

function formatBytes(b: number) {
  if (!b || b < 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(b) / Math.log(k));
  return `${parseFloat((b / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
}

const CATEGORY_ICONS: Record<string, React.ReactNode> = {
  Images:    <ImageIcon size={13} className="text-pink-400 flex-shrink-0" />,
  Videos:    <Video size={13} className="text-purple-400 flex-shrink-0" />,
  Audio:     <Music size={13} className="text-blue-400 flex-shrink-0" />,
  Documents: <FileText size={13} className="text-yellow-400 flex-shrink-0" />,
  Archives:  <Archive size={13} className="text-orange-400 flex-shrink-0" />,
  APK:       <Package size={13} className="text-green-400 flex-shrink-0" />,
  Other:     <File size={13} className="text-slate-400 flex-shrink-0" />,
};

const CATEGORIES = ['All', 'Images', 'Videos', 'Audio', 'Documents', 'Archives', 'APK', 'Other'];

// ─────────────────────────────────────────────────────────────────────────────
// File table — shared between both tabs
// ─────────────────────────────────────────────────────────────────────────────
function FileTable({
  files,
  selectedFiles,
  toggleFileSelection,
  onSelectAll,
  onClearSelection,
  onRecover,
  emptyMessage,
}: {
  files: ScannedFile[];
  selectedFiles: Set<number>;
  toggleFileSelection: (id: number) => void;
  onSelectAll: () => void;
  onClearSelection: () => void;
  onRecover: () => void;
  emptyMessage: string;
}) {
  const [search, setSearch] = useState('');
  const [filterCategory, setFilterCategory] = useState('All');
  const [sortBy, setSortBy] = useState<'name' | 'size' | 'date'>('name');
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);
  const loaderRef = useRef<HTMLDivElement>(null);

  const filtered = useMemo(() => {
    let result = [...files];
    if (filterCategory !== 'All')
      result = result.filter(f => f.category === filterCategory);
    if (search.trim()) {
      const q = search.toLowerCase();
      result = result.filter(
        f => f.name.toLowerCase().includes(q) || f.path.toLowerCase().includes(q)
      );
    }
    result.sort((a, b) => {
      if (sortBy === 'size') return (b.size ?? 0) - (a.size ?? 0);
      if (sortBy === 'date') return (b.discovered_at ?? '').localeCompare(a.discovered_at ?? '');
      return a.name.localeCompare(b.name);
    });
    return result;
  }, [files, filterCategory, search, sortBy]);

  useEffect(() => { setVisibleCount(PAGE_SIZE); }, [filterCategory, search, sortBy]);

  useEffect(() => {
    const el = loaderRef.current;
    if (!el) return;
    const obs = new IntersectionObserver(
      ([entry]) => { if (entry.isIntersecting) setVisibleCount(p => Math.min(p + PAGE_SIZE, filtered.length)); },
      { threshold: 0.1 }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, [filtered.length]);

  const visible = useMemo(() => filtered.slice(0, visibleCount), [filtered, visibleCount]);

  const categoryCount = useMemo(() => {
    const c: Record<string, number> = {};
    files.forEach(f => { c[f.category] = (c[f.category] ?? 0) + 1; });
    return c;
  }, [files]);

  const selectedInView = filtered.filter(f => selectedFiles.has(f.id)).length;

  return (
    <div className="flex flex-col flex-1 overflow-hidden min-h-0">
      {/* Toolbar */}
      <div className="px-4 py-3 border-b border-surface-border flex-shrink-0 space-y-2">
        {/* Category pills */}
        <div className="flex gap-1.5 flex-wrap">
          {CATEGORIES.map(cat => (
            <button
              key={cat}
              onClick={() => setFilterCategory(cat)}
              className={`px-2.5 py-0.5 rounded-full text-xs font-medium transition-colors ${
                filterCategory === cat
                  ? 'bg-brand-600 text-white'
                  : 'bg-surface-DEFAULT text-slate-400 hover:text-slate-200 border border-surface-border'
              }`}
            >
              {cat}
              {cat !== 'All' && categoryCount[cat]
                ? <span className="ml-1 opacity-60">{categoryCount[cat].toLocaleString()}</span>
                : null}
            </button>
          ))}
        </div>

        {/* Search + sort + actions */}
        <div className="flex gap-2 items-center">
          <div className="relative flex-1 max-w-xs">
            <Search size={12} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500" />
            <input
              type="text"
              value={search}
              onChange={e => setSearch(e.target.value)}
              placeholder={`Search ${files.length.toLocaleString()} files…`}
              className="w-full pl-7 pr-3 py-1.5 bg-surface-DEFAULT border border-surface-border rounded-lg text-xs text-slate-300 placeholder-slate-600 focus:outline-none focus:border-brand-500"
            />
          </div>
          <select
            value={sortBy}
            onChange={e => setSortBy(e.target.value as typeof sortBy)}
            className="px-2 py-1.5 bg-surface-DEFAULT border border-surface-border rounded-lg text-xs text-slate-300 focus:outline-none focus:border-brand-500"
          >
            <option value="name">Name</option>
            <option value="size">Size</option>
            <option value="date">Date</option>
          </select>

          <div className="ml-auto flex gap-2">
            {selectedFiles.size > 0 ? (
              <>
                <button onClick={onClearSelection} className="btn-secondary text-xs py-1">
                  Clear ({selectedFiles.size.toLocaleString()})
                </button>
                <button onClick={onRecover} className="btn-primary text-xs py-1 flex items-center gap-1">
                  <ShieldCheck size={12} />
                  Recover {selectedFiles.size.toLocaleString()}
                </button>
              </>
            ) : (
              <button onClick={onSelectAll} className="btn-secondary text-xs py-1 flex items-center gap-1">
                <CheckSquare size={12} />
                Select All
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Table */}
      <div className="flex-1 overflow-auto min-h-0">
        {filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-16 text-slate-500 text-sm gap-2">
            <FolderOpen size={28} className="text-slate-600" />
            {emptyMessage}
          </div>
        ) : (
          <>
            <table className="w-full text-xs">
              <thead className="bg-surface-card border-b border-surface-border sticky top-0 z-10">
                <tr>
                  <th className="w-8 px-3 py-2 text-left">
                    <button onClick={selectedInView === filtered.length ? onClearSelection : onSelectAll}>
                      {selectedInView > 0 && selectedInView === filtered.length
                        ? <CheckSquare size={13} className="text-brand-400" />
                        : <Square size={13} className="text-slate-500" />}
                    </button>
                  </th>
                  <th className="px-3 py-2 text-left text-slate-400 font-medium uppercase tracking-wider">File</th>
                  <th className="px-3 py-2 text-left text-slate-400 font-medium uppercase tracking-wider w-24">Type</th>
                  <th className="px-3 py-2 text-left text-slate-400 font-medium uppercase tracking-wider w-20">Size</th>
                  <th className="px-3 py-2 text-left text-slate-400 font-medium uppercase tracking-wider">Path</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-border/40">
                {visible.map(file => (
                  <tr
                    key={file.id}
                    onClick={() => toggleFileSelection(file.id)}
                    className={`cursor-pointer transition-colors ${
                      selectedFiles.has(file.id) ? 'bg-brand-900/25' : 'hover:bg-surface-hover'
                    }`}
                  >
                    <td className="px-3 py-2">
                      {selectedFiles.has(file.id)
                        ? <CheckSquare size={13} className="text-brand-400" />
                        : <Square size={13} className="text-slate-700" />}
                    </td>
                    <td className="px-3 py-2 max-w-0">
                      <div className="flex items-center gap-1.5 min-w-0">
                        {CATEGORY_ICONS[file.category] ?? CATEGORY_ICONS.Other}
                        <span className="text-slate-200 truncate font-medium" title={file.name}>
                          {file.name}
                        </span>
                        {file.is_duplicate === 1 && (
                          <span className="text-xs bg-orange-900/50 text-orange-300 px-1 rounded flex-shrink-0">DUP</span>
                        )}
                        {file.is_corrupted === 1 && (
                          <AlertCircle size={11} className="text-red-400 flex-shrink-0" />
                        )}
                      </div>
                    </td>
                    <td className="px-3 py-2 text-slate-500">{file.category}</td>
                    <td className="px-3 py-2 text-slate-400 font-mono">{formatBytes(file.size)}</td>
                    <td className="px-3 py-2 text-slate-600 font-mono truncate max-w-xs" title={file.path}>
                      {file.path}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            {visibleCount < filtered.length && (
              <div
                ref={loaderRef}
                className="flex items-center justify-center py-3 gap-2 text-slate-600 text-xs"
              >
                <ChevronDown size={13} />
                {visibleCount.toLocaleString()} of {filtered.length.toLocaleString()} — scroll for more
              </div>
            )}
          </>
        )}
      </div>

      {/* Footer */}
      <div className="px-4 py-2 border-t border-surface-border bg-surface-card flex items-center justify-between text-xs text-slate-500 flex-shrink-0">
        <span>
          {Math.min(visibleCount, filtered.length).toLocaleString()} / {filtered.length.toLocaleString()} shown
          {filtered.length !== files.length && ` · ${files.length.toLocaleString()} total`}
        </span>
        {selectedFiles.size > 0 && (
          <span className="text-brand-400 font-medium">{selectedFiles.size.toLocaleString()} selected</span>
        )}
      </div>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Main FilesPage — two tabs: Recoverable vs Present
// ─────────────────────────────────────────────────────────────────────────────
export function FilesPage() {
  const {
    files,
    selectedFiles,
    toggleFileSelection,
    selectAllFiles,
    clearSelection,
    currentSession,
    setActiveTab,
  } = useAppStore();

  const [activeFileTab, setActiveFileTab] = useState<'recoverable' | 'present'>('recoverable');

  // Split files by status
  const recoverableFiles = useMemo(
    () => files.filter(f => f.file_status === 'recoverable'),
    [files]
  );
  const presentFiles = useMemo(
    () => files.filter(f => f.file_status !== 'recoverable'),
    [files]
  );

  const totalSize = useMemo(
    () => files.reduce((acc, f) => acc + (f.size ?? 0), 0),
    [files]
  );

  const handleSelectAll = useCallback(() => {
    if (selectedFiles.size > 0) clearSelection();
    else selectAllFiles();
  }, [selectedFiles.size, clearSelection, selectAllFiles]);

  if (files.length === 0) {
    return (
      <div className="flex-1 overflow-auto p-6">
        <h1 className="text-2xl font-bold text-white mb-6">Files</h1>
        <div className="flex flex-col items-center justify-center py-24 text-center">
          <FolderOpen size={36} className="text-slate-500 mb-3" />
          <p className="text-slate-300 font-medium">No files scanned yet</p>
          <p className="text-slate-500 text-sm mt-1">Run a scan from the Scan tab to find files on your device.</p>
          <button onClick={() => setActiveTab('scan')} className="btn-primary mt-4">Go to Scan</button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col overflow-hidden">

      {/* ── Page header ──────────────────────────────────────────────── */}
      <div className="px-6 pt-5 pb-0 border-b border-surface-border flex-shrink-0">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h1 className="text-xl font-bold text-white">Files</h1>
            <p className="text-slate-400 text-xs mt-0.5">
              Session #{currentSession?.id} ·{' '}
              {files.length.toLocaleString()} files · {formatBytes(totalSize)}
            </p>
          </div>
        </div>

        {/* ── Summary stats ─────────────────────────────────────────── */}
        <div className="grid grid-cols-2 gap-3 mb-4">
          {/* Recoverable card */}
          <button
            onClick={() => setActiveFileTab('recoverable')}
            className={`rounded-xl p-3 border text-left transition-all ${
              activeFileTab === 'recoverable'
                ? 'bg-red-900/20 border-red-600 ring-1 ring-red-600'
                : 'bg-surface-DEFAULT border-surface-border hover:border-red-700'
            }`}
          >
            <div className="flex items-center gap-2 mb-1">
              <div className="w-7 h-7 rounded-lg bg-red-900/50 border border-red-700 flex items-center justify-center">
                <Trash2 size={13} className="text-red-400" />
              </div>
              <span className="text-sm font-semibold text-red-300">Recoverable Files</span>
            </div>
            <p className="text-2xl font-bold text-white">{recoverableFiles.length.toLocaleString()}</p>
            <p className="text-xs text-slate-400 mt-0.5">
              Deleted / trashed — can be recovered to your PC
            </p>
            {recoverableFiles.length === 0 && (
              <p className="text-xs text-slate-600 mt-1 italic">None found in this scan</p>
            )}
          </button>

          {/* Present card */}
          <button
            onClick={() => setActiveFileTab('present')}
            className={`rounded-xl p-3 border text-left transition-all ${
              activeFileTab === 'present'
                ? 'bg-brand-900/20 border-brand-600 ring-1 ring-brand-600'
                : 'bg-surface-DEFAULT border-surface-border hover:border-brand-700'
            }`}
          >
            <div className="flex items-center gap-2 mb-1">
              <div className="w-7 h-7 rounded-lg bg-brand-900/50 border border-brand-700 flex items-center justify-center">
                <HardDrive size={13} className="text-brand-400" />
              </div>
              <span className="text-sm font-semibold text-brand-300">Present Files</span>
            </div>
            <p className="text-2xl font-bold text-white">{presentFiles.length.toLocaleString()}</p>
            <p className="text-xs text-slate-400 mt-0.5">
              Currently on device — backup or copy to PC
            </p>
          </button>
        </div>

        {/* ── Tab bar ───────────────────────────────────────────────── */}
        <div className="flex gap-0 -mb-px">
          <button
            onClick={() => setActiveFileTab('recoverable')}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors flex items-center gap-1.5 ${
              activeFileTab === 'recoverable'
                ? 'border-red-500 text-red-300'
                : 'border-transparent text-slate-500 hover:text-slate-300'
            }`}
          >
            <Trash2 size={13} />
            Recoverable
            <span className={`text-xs px-1.5 py-0.5 rounded-full ${
              activeFileTab === 'recoverable' ? 'bg-red-900/60 text-red-300' : 'bg-surface-DEFAULT text-slate-500'
            }`}>
              {recoverableFiles.length.toLocaleString()}
            </span>
          </button>
          <button
            onClick={() => setActiveFileTab('present')}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors flex items-center gap-1.5 ${
              activeFileTab === 'present'
                ? 'border-brand-500 text-brand-300'
                : 'border-transparent text-slate-500 hover:text-slate-300'
            }`}
          >
            <HardDrive size={13} />
            Present on Device
            <span className={`text-xs px-1.5 py-0.5 rounded-full ${
              activeFileTab === 'present' ? 'bg-brand-900/60 text-brand-300' : 'bg-surface-DEFAULT text-slate-500'
            }`}>
              {presentFiles.length.toLocaleString()}
            </span>
          </button>
        </div>
      </div>

      {/* ── Info banner ───────────────────────────────────────────────── */}
      {activeFileTab === 'recoverable' && recoverableFiles.length > 0 && (
        <div className="px-6 py-2 bg-red-900/10 border-b border-red-900/30 flex items-center gap-2 text-xs text-red-300 flex-shrink-0">
          <Info size={12} className="flex-shrink-0" />
          These files were found in trash or deleted folders. Select them and click Recover to copy them to your PC.
        </div>
      )}
      {activeFileTab === 'present' && (
        <div className="px-6 py-2 bg-brand-900/10 border-b border-brand-900/30 flex items-center gap-2 text-xs text-brand-300 flex-shrink-0">
          <Info size={12} className="flex-shrink-0" />
          These files currently exist on your device. You can back them up by selecting and recovering to your PC.
        </div>
      )}

      {/* ── File table ───────────────────────────────────────────────── */}
      {activeFileTab === 'recoverable' ? (
        <FileTable
          files={recoverableFiles}
          selectedFiles={selectedFiles}
          toggleFileSelection={toggleFileSelection}
          onSelectAll={handleSelectAll}
          onClearSelection={clearSelection}
          onRecover={() => setActiveTab('recovery')}
          emptyMessage="No recoverable (deleted/trashed) files found in this scan"
        />
      ) : (
        <FileTable
          files={presentFiles}
          selectedFiles={selectedFiles}
          toggleFileSelection={toggleFileSelection}
          onSelectAll={handleSelectAll}
          onClearSelection={clearSelection}
          onRecover={() => setActiveTab('recovery')}
          emptyMessage="No present files found"
        />
      )}
    </div>
  );
}
