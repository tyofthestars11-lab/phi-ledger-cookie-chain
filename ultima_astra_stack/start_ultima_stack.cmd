@echo off
setlocal
cd /d "C:\Users\tyoft\OS3\aipi-lite-flash\ultima_astra_stack"
set "DOCKER=C:\Program Files\Docker\Docker\resources\bin\docker.exe"
set "LOG=%~dp0auto_start.log"
>>"%LOG%" echo [%DATE% %TIME%] Waiting for Docker engine
set /a tries=0
:wait
"%DOCKER%" info >nul 2>&1
if not errorlevel 1 goto ready
set /a tries+=1
if %tries% GEQ 60 goto failed
timeout /t 5 /nobreak >nul
goto wait
:ready
>>"%LOG%" echo [%DATE% %TIME%] Docker engine ready; starting stack
"%DOCKER%" compose up -d >>"%LOG%" 2>&1
set "RC=%ERRORLEVEL%"
>>"%LOG%" echo [%DATE% %TIME%] compose exit=%RC%
if not "%RC%"=="0" exit /b %RC%
set /a vtries=0
:vwait
curl.exe -s -m 2 http://127.0.0.1:8091/health >nul 2>&1
if not errorlevel 1 goto launch
set /a vtries+=1
if %vtries% GEQ 30 goto launch
timeout /t 1 /nobreak >nul
goto vwait
:launch
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" (
    >>"%LOG%" echo [%DATE% %TIME%] Opening Ultima visualizer full screen
    if exist "%LOCALAPPDATA%\UltimaAstraVisualizer" rd /s /q "%LOCALAPPDATA%\UltimaAstraVisualizer" >nul 2>&1
    start "" "%ProgramFiles%\Google\Chrome\Application\chrome.exe" --no-first-run --no-default-browser-check --disable-session-crashed-bubble --user-data-dir="%LOCALAPPDATA%\UltimaAstraVisualizer" --kiosk http://127.0.0.1:8091/
    timeout /t 3 /nobreak >nul
    powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "C:\Users\tyoft\OS3\aipi-lite-flash\tools\focus_visualizer.ps1" >>"%LOG%" 2>&1
)
exit /b 0
:failed
>>"%LOG%" echo [%DATE% %TIME%] Docker engine not ready after 5 minutes
exit /b 1
