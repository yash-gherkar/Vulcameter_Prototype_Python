@echo off
cd /d "C:\Users\yash.gherkar\Desktop\Vulcameter_Prototype_PY"

echo Starting Flask backend...
start cmd /k python server.py

timeout /t 2 >nul

echo Launching Electron app...
npm start

pause
