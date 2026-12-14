# Resume button (owner's request, 11 Dec 2026): undoes pause_bots.ps1, then runs monday_start.ps1
# (enables the GOLD_UNIFIED_* tasks, opens MT5, starts the watchdog and the dashboard, then reports). Places no order.
$root = 'C:\GOLD_UNIFIED'
$log = Join-Path $root 'reports\status\PAUSE_RESUME.log'
function Note($t) { $line = "{0:yyyy-MM-dd HH:mm:ss}  {1}" -f (Get-Date), $t; Add-Content -Path $log -Value $line -Encoding utf8; Write-Output $line }
Note '===== RESUME BOTS ====='
Remove-Item (Join-Path $root 'work\BOTS_PAUSED.txt') -ErrorAction SilentlyContinue
try { Enable-ScheduledTask -TaskName 'RiskDesk_Monday_Start' -ErrorAction Stop | Out-Null; Note 'enabled RiskDesk_Monday_Start' } catch { Note "FAILED to enable RiskDesk_Monday_Start: $($_.Exception.Message)" }
Note 'starting everything (takes about 4 minutes, then shows a report)'
& (Join-Path $root 'scripts\monday_start.ps1')
