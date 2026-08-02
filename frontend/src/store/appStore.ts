import { create } from 'zustand';
import type { Device, ScannedFile, ScanSession, AnalysisReport } from '../api/client';

interface ScanProgress {
  sessionId: number;
  current: number;
  total: number;
  currentPath: string;
  status: 'running' | 'completed' | 'failed';
  scanType: 'quick' | 'deep';
}

interface RecoveryProgress {
  sessionId: number;
  current: number;
  total: number;
  currentFile: string;
  status: 'running' | 'completed' | 'failed';
  success?: number;
  failed?: number;
}

interface AppState {
  // Backend connection
  backendOnline: boolean;
  setBackendOnline: (v: boolean) => void;

  // Devices
  devices: Device[];
  selectedDevice: Device | null;
  setDevices: (d: Device[]) => void;
  setSelectedDevice: (d: Device | null) => void;

  // Scans
  currentSession: ScanSession | null;
  setCurrentSession: (s: ScanSession | null) => void;
  scanProgress: ScanProgress | null;
  setScanProgress: (p: ScanProgress | null) => void;

  // Files
  files: ScannedFile[];
  setFiles: (f: ScannedFile[]) => void;
  selectedFiles: Set<number>;
  toggleFileSelection: (id: number) => void;
  selectAllFiles: () => void;
  clearSelection: () => void;

  // Recovery
  recoveryProgress: RecoveryProgress | null;
  setRecoveryProgress: (p: RecoveryProgress | null) => void;
  recoveryDestDir: string;
  setRecoveryDestDir: (d: string) => void;

  // Analysis
  analysisReport: AnalysisReport | null;
  setAnalysisReport: (r: AnalysisReport | null) => void;

  // UI
  activeTab: string;
  setActiveTab: (t: string) => void;
  isScanning: boolean;
  setIsScanning: (v: boolean) => void;
  isRecovering: boolean;
  setIsRecovering: (v: boolean) => void;
}

export const useAppStore = create<AppState>((set) => ({
  backendOnline: false,
  setBackendOnline: (v) => set({ backendOnline: v }),

  devices: [],
  selectedDevice: null,
  setDevices: (d) => set({ devices: d }),
  setSelectedDevice: (d) => set({ selectedDevice: d }),

  currentSession: null,
  setCurrentSession: (s) => set({ currentSession: s }),
  scanProgress: null,
  setScanProgress: (p) => set({ scanProgress: p }),

  files: [],
  setFiles: (f) => set({ files: f }),
  selectedFiles: new Set(),
  toggleFileSelection: (id) =>
    set((state) => {
      const next = new Set(state.selectedFiles);
      if (next.has(id)) next.delete(id); else next.add(id);
      return { selectedFiles: next };
    }),
  selectAllFiles: () =>
    set((state) => ({ selectedFiles: new Set(state.files.map((f) => f.id)) })),
  clearSelection: () => set({ selectedFiles: new Set() }),

  recoveryProgress: null,
  setRecoveryProgress: (p) => set({ recoveryProgress: p }),
  recoveryDestDir: '',
  setRecoveryDestDir: (d) => set({ recoveryDestDir: d }),

  analysisReport: null,
  setAnalysisReport: (r) => set({ analysisReport: r }),

  activeTab: 'devices',
  setActiveTab: (t) => set({ activeTab: t }),
  isScanning: false,
  setIsScanning: (v) => set({ isScanning: v }),
  isRecovering: false,
  setIsRecovering: (v) => set({ isRecovering: v }),
}));
