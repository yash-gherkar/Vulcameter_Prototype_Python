const { app, BrowserWindow, ipcMain } = require('electron');
const path = require('path');
const { spawn } = require('child_process');

function createWindow() {
  const win = new BrowserWindow({
    width: 1200,
    height: 800,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
    }
  });

  win.loadFile('index.html');
}

app.whenReady().then(() => {
  createWindow();
});

// Handle plot generation from frontend
ipcMain.handle('generate-plot', async (event, params) => {
  return new Promise((resolve, reject) => {
    // ✅ Get full path to the Python script
    const scriptPath = path.join(__dirname, 'plot_from_cli.py');

    // ✅ Spawn Python process in correct directory
    const process = spawn('python', [scriptPath], {
      cwd: __dirname
    });

    let output = '';
    let error = '';

    process.stdout.on('data', data => {
      output += data.toString();
    });

    process.stderr.on('data', data => {
      error += data.toString();
    });

    process.on('close', code => {
      if (code !== 0) {
        console.error(`[PYTHON ERROR]: ${error}`);
        reject(`Python script failed with code ${code}\n${error}`);
      } else if (!output) {
        reject('Python script returned no output.');
      } else {
        try {
          const json = JSON.parse(output);
          resolve(json);
        } catch (e) {
          console.error(`Failed to parse output: ${output}`);
          reject('Failed to parse Python output as JSON.');
        }
      }
    });

    // 🔁 Send input to Python
    process.stdin.write(JSON.stringify(params));
    process.stdin.end();
  });
});
