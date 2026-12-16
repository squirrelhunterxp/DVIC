@echo off
title Disabled Veterans Input Changer v1.0 - Squirrel Hunter XP
cd /d "%~dp0"
set "LOG=%~dp0DVIC-log.txt"
echo DVIC start %date% %time% > "%LOG%"
echo.
echo  ===== DISABLED VETERANS INPUT CHANGER v1.0 =====
echo  This black window stays open and shows what is happening.
echo.
rem --- find Python: the real install first, then the shortcuts
set "PY="
if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" set PY="%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if not defined PY ( py -3 --version >nul 2>nul && set "PY=py -3" )
if not defined PY ( python --version >nul 2>nul && set "PY=python" )
if not defined PY goto nopython
echo  Python: %PY%
echo Python: %PY% >> "%LOG%"
echo.
echo  Step 1 of 3: installing the parts from the wheels folder (no internet needed)...
%PY% -m pip install --disable-pip-version-check --no-index --find-links "%~dp0wheels" pygame-ce pyserial pynput pyttsx3 >> "%LOG%" 2>&1
if errorlevel 1 (
  echo  Local parts failed, trying the internet... >> "%LOG%"
  %PY% -m pip install --disable-pip-version-check pygame-ce pyserial pynput pyttsx3 >> "%LOG%" 2>&1
)
echo  Step 2 of 3: checking every part (a check page opens in your browser)...
%PY% -m dvic.check >> "%LOG%" 2>&1
if errorlevel 1 (
  echo  CHECK FOUND A RED LIGHT. Look at the browser page that opened. Tell Claude: "check the log".
  goto end
)
echo  Step 3 of 3: starting the program window...
echo  LIVE PAGE: http://localhost:8765  (DVIC opens it once, or reuses the tab you already have open)
%PY% -u -m dvic.main %* >> "%LOG%" 2>&1
if errorlevel 1 (
  echo  The program stopped with an error. Tell Claude: "check the log".
) else (
  echo  Program closed normally.
)
goto end
:nopython
echo  PYTHON NOT FOUND.
echo PYTHON NOT FOUND >> "%LOG%"
> "%~dp0DVIC-check.html" echo ^<html^>^<body style="background:#14170f;color:#fff;font:30px Arial;padding:40px"^>^<div style="width:80px;height:80px;border-radius:50%%;background:#e5533d"^>^</div^>^<p^>RED: Python not found. Tell Claude.^</p^>^</body^>^</html^>
start "" "%~dp0DVIC-check.html"
:end
echo.
pause
