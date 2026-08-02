import { app, BrowserWindow, shell, ipcMain } from 'electron';
import { spawn, ChildProcess } from 'child_process';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

let mainWindow: BrowserWindow | null = null;
let backendProcess: ChildProcess | null = null;

const isDev = !app.isPackaged;
const VITE_DEV_SERVER_URL = 'http://localhost:5173';

function startBackend() {
  const backendDir = path.join(__dirname, '../../backend');
  const pyExe = process.platform === 'win32' ? 'py' : 'python3';
  const args = process.platform === 'win32'
    ? ['-3.11', 'api_server.py']
    : ['api_server.py'];

  backendProcess = spawn(pyExe, args, {
    cwd: backendDir,
    stdio: ['ignore', 'pipe', 'pipe'],
  });

  backendProcess.stdout?.on('data', (d: Buffer) => {
    console.log('[Backend]', d.toString());
  });
  backendProcess.stderr?.on('data', (d: Buffer) => {
    console.error('[Backend ERR]', d.toString());
  });
  backendProcess.on('exit', (code) => {
    console.log(`[Backend] exited with code ${code}`);
    backendProcess = null;
  });

  console.log(`[Main] Backend started (pid ${backendProcess.pid})`);
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 820,
    minWidth: 900,
    minHeight: 600,
    title: 'Android Recovery Solutions',
    backgroundColor: '#0f0f1a',
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      preload: path.join(__dirname, 'preload.js'),
    },
    frame: true,
  });

  if (isDev) {
    mainWindow.loadURL(VITE_DEV_SERVER_URL);
    mainWindow.webContents.openDevTools({ mode: 'detach' });
  } else {
    mainWindow.loadFile(path.join(__dirname, '../dist/index.html'));
  }

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url);
    return { action: 'deny' };
  });

  mainWindow.on('closed', () => { mainWindow = null; });
}

app.whenReady().then(() => {
  startBackend();
  // Give backend a moment to start
  setTimeout(createWindow, 1500);

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on('window-all-closed', () => {
  if (backendProcess) {
    backendProcess.kill();
    backendProcess = null;
  }
  if (process.platform !== 'darwin') app.quit();
});

app.on('before-quit', () => {
  if (backendProcess) {
    backendProcess.kill();
  }
});

// IPC: expose backend port to renderer if needed
ipcMain.handle('get-backend-url', () => 'http://127.0.0.1:8765');
