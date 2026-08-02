import React, { useEffect, useCallback } from 'react';
import { Toaster } from 'react-hot-toast';
import { Sidebar } from './components/Sidebar';
import { DevicesPage } from './components/DevicesPage';
import { ScanPage } from './components/ScanPage';
import { FilesPage } from './components/FilesPage';
import { AnalysisPage } from './components/AnalysisPage';
import { RecoveryPage } from './components/RecoveryPage';
import { ReportsPage } from './components/ReportsPage';
import { SettingsPage } from './components/SettingsPage';
import { useWebSocket, WSMessage } from './hooks/useWebSocket';
import { useAppStore } from './store/appStore';
import { apiClient } from './api/client';

function App() {
  const {
    activeTab,
    setBackendOnline,
    setScanProgress,
    setRecoveryProgress,
  } = useAppStore();

  // Handle incoming WebSocket messages
  const handleWsMessage = useCallback((msg: WSMessage) => {
    if (msg.type === 'scan_progress') {
      const d = msg.data as any;
      setScanProgress({
        sessionId: d.session_id,
        current: d.current ?? 0,
        total: d.total ?? 0,
        currentPath: d.current_path ?? '',
        status: d.status === 'completed' ? 'completed' : 'running',
        scanType: d.scan_type ?? 'quick',
      });
    } else if (msg.type === 'recovery_progress') {
      const d = msg.data as any;
      setRecoveryProgress({
        sessionId: d.session_id,
        current: d.current ?? 0,
        total: d.total ?? 0,
        currentFile: d.current_file ?? '',
        status: d.status === 'completed' ? 'completed' : 'running',
        success: d.success,
        failed: d.failed,
      });
    }
  }, [setScanProgress, setRecoveryProgress]);

  const { connected: _wsConnected } = useWebSocket(handleWsMessage);

  // Poll backend health every 5s
  useEffect(() => {
    const check = async () => {
      try {
        await apiClient.health();
        setBackendOnline(true);
      } catch {
        setBackendOnline(false);
      }
    };
    check();
    const t = setInterval(check, 5000);
    return () => clearInterval(t);
  }, [setBackendOnline]);

  const PAGE_MAP: Record<string, React.ReactNode> = {
    devices:  <DevicesPage />,
    scan:     <ScanPage />,
    files:    <FilesPage />,
    analysis: <AnalysisPage />,
    recovery: <RecoveryPage />,
    reports:  <ReportsPage />,
    settings: <SettingsPage />,
  };

  return (
    <div className="flex h-screen overflow-hidden bg-surface text-slate-200">
      <Sidebar />
      <main className="flex-1 flex flex-col overflow-hidden">
        {PAGE_MAP[activeTab] ?? <DevicesPage />}
      </main>
      <Toaster
        position="bottom-right"
        toastOptions={{
          style: {
            background: '#1a1a2e',
            color: '#e2e8f0',
            border: '1px solid #2a2a45',
            borderRadius: '10px',
            fontSize: '13px',
          },
        }}
      />
    </div>
  );
}

export default App;
