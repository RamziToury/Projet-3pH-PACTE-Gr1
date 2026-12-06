@echo off
title AgriPrecision - lancement
cd /d "%~dp0"

echo.
echo [1/4] Installation des bibliotheques Python (quelques minutes la premiere fois)...
python -m pip install -r backend\requirements.txt requests
if errorlevel 1 (
  echo.
  echo ERREUR pendant l'installation Python. Copie le texte ci-dessus et envoie-le a Claude.
  pause
  exit /b 1
)

if not exist frontend\dist\index.html (
  echo.
  echo [2/4] Installation et compilation du tableau de bord...
  pushd frontend
  call npm.cmd install
  if errorlevel 1 ( echo ERREUR npm install & popd & pause & exit /b 1 )
  call npm.cmd run build
  if errorlevel 1 ( echo ERREUR npm run build & popd & pause & exit /b 1 )
  popd
) else (
  echo [2/4] Tableau de bord deja compile.
)

echo.
echo [3/4] Demarrage de l'API (nouvelle fenetre, a laisser ouverte)...
start "API AgriPrecision" /D "%~dp0backend" cmd /k python -m uvicorn app.main:app --port 8000
timeout /t 10 /nobreak >nul

echo [4/4] Demarrage du simulateur (nouvelle fenetre, a laisser ouverte)...
start "Simulateur" /D "%~dp0" cmd /k python simulator\simulateur.py
timeout /t 6 /nobreak >nul

start "" http://localhost:8000
echo.
echo C'est lance : le tableau de bord s'ouvre dans le navigateur (http://localhost:8000).
echo Pour tout arreter : fermer les fenetres "API AgriPrecision" et "Simulateur".
pause
