# Starts the GOLD project before the Monday market open (owner's request, 29 Nov 2026) and writes reports\status\MONDAY_START.log.
# Enables the GOLD_UNIFIED_* tasks, starts the watchdog, opens the two MT5 apps and the dashboard if they are not running. Places no order and changes no setting, approval or kill file.
# The older Scalp* tasks are never touched. -CheckOnly reports the state and changes nothing.
param([switch]$CheckOnly)
$root = 'C:\GOLD_UNIFIED'
$log = Join-Path $root 'reports\status\MONDAY_START.log'
function Note($text) { $line = "{0:yyyy-MM-dd HH:mm:ss}  {1}" -f (Get-Date), $text; Add-Content -Path $log -Value $line -Encoding utf8; Write-Output $line }
$mode = if ($CheckOnly) { 'CHECK ONLY (nothing is changed)' } else { 'START' }
Note "===== Monday start: $mode ====="

if (-not $CheckOnly) {
    foreach ($t in Get-ScheduledTask -TaskName 'GOLD_UNIFIED_*') {
        try { Enable-ScheduledTask -TaskName $t.TaskName -ErrorAction Stop | Out-Null } catch { Note "FAILED to enable $($t.TaskName): $($_.Exception.Message)" }
    }
}
foreach ($exe in 'C:\Program Files\XMTrading MT5\terminal64.exe', 'C:\Program Files\XM Global MT5\terminal64.exe') {
    $running = Get-CimInstance Win32_Process -Filter "Name='terminal64.exe'" | Where-Object { $_.ExecutablePath -eq $exe }
    if ($running) { Note "MT5 already open: $exe" }
    elseif (-not $CheckOnly) { try { Start-Process -FilePath $exe -WindowStyle Minimized -ErrorAction Stop; Note "MT5 started: $exe" } catch { Note "FAILED to start MT5 $exe : $($_.Exception.Message)" } }
    else { Note "MT5 not open: $exe" }
}
if (-not $CheckOnly) {
    Start-Sleep -Seconds 20
    if ((Get-ScheduledTask -TaskName GOLD_UNIFIED_Algo_Watch).State -ne 'Running') {
        try { Start-ScheduledTask -TaskName GOLD_UNIFIED_Algo_Watch -ErrorAction Stop; Note 'Algo_Watch started' } catch { Note "FAILED to start Algo_Watch: $($_.Exception.Message)" }
    }
}
if (Get-NetTCPConnection -LocalPort 8050 -State Listen -ErrorAction SilentlyContinue) { Note 'Dashboard already running on port 8050' }
elseif (-not $CheckOnly) { Start-Process -FilePath (Join-Path $root 'dashboard_web\start_dashboard.bat') -WorkingDirectory (Join-Path $root 'dashboard_web') -WindowStyle Minimized; Note 'Dashboard started' }
else { Note 'Dashboard not running' }

if (-not $CheckOnly) { Start-Sleep -Seconds 200 }                      # let the scheduled checks run at least once

foreach ($t in Get-ScheduledTask -TaskName 'GOLD_UNIFIED_*' | Sort-Object TaskName) {
    $i = $t | Get-ScheduledTaskInfo
    Note ("task {0,-30} {1,-8} last run {2:dd-MMM HH:mm} result {3}" -f $t.TaskName, $t.State, $i.LastRunTime, $i.LastTaskResult)
}
foreach ($f in Get-ChildItem (Join-Path $root 'reports\status\*heartbeat.json')) {
    try { $h = Get-Content $f.FullName -Raw | ConvertFrom-Json; $age = [int]((Get-Date).ToUniversalTime() - ([datetimeoffset]$h.utc).UtcDateTime).TotalMinutes; Note "heartbeat $($f.BaseName): $($h.state), $age min old" }
    catch { Note "heartbeat $($f.BaseName): unreadable" }
}
Note "Dashboard listening: $([bool](Get-NetTCPConnection -LocalPort 8050 -State Listen -ErrorAction SilentlyContinue))"
Note '===== end ====='
