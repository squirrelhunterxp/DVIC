@echo off
title DVIC v1.0 - Install Voice (offline) - Squirrel Hunter XP
cd /d "%~dp0"
set "LOG=%~dp0DVIC-voice-install-log.txt"
echo Voice install %date% %time% > "%LOG%"
echo.
echo  ===== DVIC VOICE COMMANDS - ONE-TIME INSTALL =====
echo  This adds offline voice: the Vosk engine (from the wheels\voice folder, no internet)
echo  and the small English voice model (about 40 MB, downloaded once from alphacephei.com).
echo  Nothing you say is ever saved or sent. Close this window now if you don't want it.
echo.
pause
set "PY="
if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" set PY="%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if not defined PY ( py -3 --version >nul 2>nul && set "PY=py -3" )
if not defined PY ( python --version >nul 2>nul && set "PY=python" )
if not defined PY ( echo  PYTHON NOT FOUND. Tell Claude. & goto end )
echo  Step 1 of 2: installing the voice engine...
%PY% -m pip install --disable-pip-version-check --no-index --find-links "%~dp0wheels\voice" vosk sounddevice >> "%LOG%" 2>&1
if errorlevel 1 (
  echo  Local files failed, trying the internet... >> "%LOG%"
  %PY% -m pip install --disable-pip-version-check vosk sounddevice >> "%LOG%" 2>&1
)
if errorlevel 1 ( echo  ENGINE INSTALL FAILED. Tell Claude: "check the voice log". & goto end )
echo  Step 2 of 2: downloading the voice model (about 40 MB)...
if not exist "%~dp0voice-model" mkdir "%~dp0voice-model"
powershell -NoProfile -Command "try { $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -Uri 'https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip' -OutFile '%~dp0voice-model\model.zip'; Expand-Archive -Force '%~dp0voice-model\model.zip' '%~dp0voice-model'; Remove-Item '%~dp0voice-model\model.zip'; exit 0 } catch { Write-Output $_; exit 1 }" >> "%LOG%" 2>&1
if errorlevel 1 ( echo  MODEL DOWNLOAD FAILED. Tell Claude: "check the voice log". & goto end )
echo.
echo  VOICE IS INSTALLED. Start DVIC again with Run DVIC.bat.
echo  Talk: hold SELECT (-) on the Pro 2 and say a command, like "reload".
:end
echo.
pause
