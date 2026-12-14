@echo off
rem Starts the read-only GOLD dashboard (http://127.0.0.1:8050) in a restart loop and opens the browser.
cd /d "%~dp0"
rem While the owner has paused the bots (Pause bots button), do not start after a restart.
if exist "..\work\BOTS_PAUSED.txt" exit /b
rem A dashboard is already running (for example started by hand before signing in again): just open the page.
netstat -ano | findstr /r /c:":8050 .*LISTENING" >nul && (start http://127.0.0.1:8050 & exit /b)
start "" /min cmd /c "timeout /t 3 >nul & start http://127.0.0.1:8050"
:loop
python -X utf8 server.py
echo.
echo Dashboard stopped (%date% %time%). Restarting in 5 seconds. Close this window to stop it.
timeout /t 5 >nul
goto loop
