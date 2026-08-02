import axios from 'axios';

const BASE_URL = 'http://127.0.0.1:8765';

export const api = axios.create({
  baseURL: BASE_URL,
  timeout: 30000,
});

// ── Types ──────────────────────────────────────────────────────────────────

export interface Device {
  serial: string;
  model: string;
  manufacturer: string;
  android_version: string;
  battery_level: number;
  storage_total: number;
  storage_used: number;
  storage_free: number;
  root_status: string;
  tier: number;
  tier_description: string;
  storage?: {
    total: number;
    used: number;
    free: number;
    breakdown: Record<string, number>;
    sd_card: boolean;
    sd_card_path: string;
  };
}

export interface ScannedFile {
  id: number;
  path: string;
  name: string;
  size: number;
  file_type: string;
  category: string;
  sha256: string;
  recovery_score: number;
  recovery_rating: string;
  tier: number;
  is_duplicate: number;
  is_corrupted: number;
  file_status: string;       // "present" | "recoverable"
  last_modified: string;
  discovered_at: string;
  session_id: number;
  device_serial: string;
}

export interface ScanSession {
  id: number;
  device_serial: string;
  session_type: string;
  tier: number;
  status: string;
  started_at: string;
  completed_at: string | null;
  total_files: number;
}

export interface AnalysisReport {
  session_id: number;
  device_serial: string;
  total_storage: number;
  used_storage: number;
  junk_size: number;
  duplicate_count: number;
  large_file_count: number;
  category_breakdown: Record<string, number>;
  health_score: number;
  recommendations: string[];
  analyzed_at: string;
}

export interface RecoveryResult {
  file_path: string;
  dest_path: string;
  success: boolean;
  sha256_before: string;
  sha256_after: string;
  verified: boolean;
  error_msg: string;
}

// ── API Methods ────────────────────────────────────────────────────────────

export const apiClient = {
  health: () => api.get<{ status: string; version: string }>('/health'),

  // Devices
  getDevices: () => api.get<{ devices: Device[] }>('/devices'),
  getDevice: (serial: string) => api.get<Device>(`/devices/${serial}`),

  // Scans
  startQuickScan: (serial: string) =>
    api.post<{ session_id: number; status: string; tier: number }>('/scan/quick', { serial }),
  startDeepScan: (serial: string) =>
    api.post<{ session_id: number; status: string; tier: number }>('/scan/deep', { serial }),
  getScanStatus: (sessionId: number) =>
    api.get<ScanSession>(`/scan/${sessionId}/status`),
  getScanFiles: (sessionId: number) =>
    api.get<{ session_id: number; total: number; files: ScannedFile[] }>(`/scan/${sessionId}/files`),

  // Files
  getFile: (fileId: number) => api.get<ScannedFile>(`/files/${fileId}`),
  getFilePreview: (fileId: number) =>
    api.post<{ file_id: number; preview: string }>(`/files/${fileId}/preview`),

  // Recovery
  startRecovery: (serial: string, fileIds: number[], destDir: string) =>
    api.post<{ session_id: number; status: string; file_count: number }>('/recover', {
      serial, file_ids: fileIds, dest_dir: destDir,
    }),
  getRecoveryStatus: (sessionId: number) =>
    api.get<{ session_id: number; session: ScanSession; queue: Record<string, unknown> }>(`/recover/${sessionId}/status`),

  // Analysis
  getAnalysis: (sessionId: number) => api.get<AnalysisReport>(`/analysis/${sessionId}`),

  // Reports
  getReport: (sessionId: number) => api.get(`/report/${sessionId}`),

  // Settings
  getSettings: () => api.get<Record<string, unknown>>('/settings'),
  updateSettings: (settings: Record<string, unknown>) =>
    api.post('/settings', { settings }),

  // Logs
  getLogs: (limit = 100) => api.get(`/logs?limit=${limit}`),
};

export const WS_URL = `ws://127.0.0.1:8765/ws`;
