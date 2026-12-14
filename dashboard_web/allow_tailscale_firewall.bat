@echo off
rem One-time: lets Tailscale devices (100.64.0.0/10 only) reach the dashboard on TCP port 8050 through Windows Firewall.
rem Needs administrator rights: it asks for permission (UAC). It only adds ONE inbound rule; nothing else is changed.
net session >nul 2>&1
if %errorlevel% neq 0 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
powershell -NoProfile -Command "if (-not (Get-NetFirewallRule -DisplayName 'GOLD dashboard 8050 (Tailscale only)' -ErrorAction SilentlyContinue)) { New-NetFirewallRule -DisplayName 'GOLD dashboard 8050 (Tailscale only)' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8050 -RemoteAddress 100.64.0.0/10 -Profile Any | Out-Null; 'rule added' } else { 'rule already exists' }"
echo.
pause
