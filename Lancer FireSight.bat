@echo off
rem Double-cliquez pour lancer FireSight dans le navigateur.
cd /d "%~dp0"
if not exist venv\Scripts\python.exe (
  echo Il faut d abord installer FireSight : voir README.md
  pause
  exit /b 1
)
echo FireSight demarre. Gardez cette fenetre ouverte pendant la demo.
venv\Scripts\python.exe -m streamlit run app\app.py --server.address 127.0.0.1
pause
