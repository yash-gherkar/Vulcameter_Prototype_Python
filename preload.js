const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('electronAPI', {
  generatePlot: (params) => ipcRenderer.invoke('generate-plot', params)
});
