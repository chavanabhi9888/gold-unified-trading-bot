# Pause button (owner's request, 11 Dec 2026): stops every GOLD bot, MT5 and the dashboard so the laptop is free.
# Open trades are NOT closed: they stay at XM with their stop loss and target. Places no order, touches no approval or kill file.
# -DryRun only shows what would happen.
param([switch]$DryRun)
$root = 'C:\GOLD_UNIFIED'
$flag = Join-Path $root 'work\BOTS_PAUSED.txt'
$log = Join-Path $root 'reports\status\PAUSE_RESUME.log'
function Note($t) { $line = "{0:yyyy-MM-dd HH:mm:ss}  {1}" -f (Get-Date), $t; if (-not $DryRun) { Add-Content -Path $log -Value $line -Encoding utf8 }; Write-Output $line }
Note "===== PAUSE BOTS $(if ($DryRun) {'(dry run, nothing changed)'}) ====="

$tasks = @(Get-ScheduledTask -TaskName 'GOLD_UNIFIED_*') + @(Get-ScheduledTask -TaskName 'RiskDesk_Monday_Start' -ErrorAction SilentlyContinue)
# 1. stop new runs first
foreach ($t in $tasks) {
    if ($DryRun) { Note "would disable task $($t.TaskName)"; continue }
    try { Disable-ScheduledTask -TaskName $t.TaskName -ErrorAction Stop | Out-Null; Note "disabled $($t.TaskName)" } catch { Note "FAILED to disable $($t.TaskName): $($_.Exception.Message)" }
}
if (-not $DryRun) { New-Item -ItemType Directory -Force (Split-Path $flag) | Out-Null; Set-Content -Path $flag -Value "Bots paused by the owner at $(Get-Date). Double-click 'Resume bots' to start again." -Encoding utf8 }

# 2. let a bot check that is half-way through finish (max 90 s), then stop the long-running watchdog
if (-not $DryRun) {
    for ($i = 0; $i -lt 45; $i++) {
        $busy = Get-ScheduledTask -TaskName 'GOLD_UNIFIED_*' | Where-Object { $_.State -eq 'Running' -and $_.TaskName -notin 'GOLD_UNIFIED_Algo_Watch', 'GOLD_UNIFIED_Dashboard_Start' } # these two run all the time
        if (-not $busy) { break }
        Start-Sleep -Seconds 2
    }
}
foreach ($t in Get-ScheduledTask -TaskName 'GOLD_UNIFIED_*' | Where-Object State -eq 'Running') {
    if ($DryRun) { Note "would stop running task $($t.TaskName)"; continue }
    Stop-ScheduledTask -TaskName $t.TaskName -ErrorAction SilentlyContinue; Note "stopped $($t.TaskName)"
}

# 3. close the dashboard (its restart loop window first, then the server) and any GOLD python left
$procs = Get-CimInstance Win32_Process | Where-Object {
    ($_.Name -eq 'cmd.exe' -and $_.CommandLine -match 'start_dashboard\.bat') -or
    ($_.Name -match '^pythonw?\.exe$' -and ($_.CommandLine -match 'GOLD_UNIFIED' -or ($_.CommandLine -match 'server\.py' -and $_.ExecutablePath))) }
foreach ($p in $procs) {
    if ($p.Name -match 'python' -and $p.CommandLine -match 'server\.py' -and $p.CommandLine -notmatch 'GOLD_UNIFIED') {
        $parent = Get-CimInstance Win32_Process -Filter "ProcessId=$($p.ParentProcessId)" -ErrorAction SilentlyContinue
        if (-not ($parent -and $parent.CommandLine -match 'start_dashboard\.bat')) { continue }   # some other program's server.py: leave it
    }
    if ($DryRun) { Note "would close $($p.Name) $($p.ProcessId): $($p.CommandLine)"; continue }
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue; Note "closed $($p.Name) $($p.ProcessId)"
}

# 4. close MT5
foreach ($m in Get-Process terminal64 -ErrorAction SilentlyContinue) {
    if ($DryRun) { Note "would close MT5 $($m.Path)"; continue }
    $m.CloseMainWindow() | Out-Null
    if (-not $m.WaitForExit(15000)) { Stop-Process -Id $m.Id -Force -ErrorAction SilentlyContinue }
    Note "closed MT5 $($m.Path)"
}
Note 'All bots paused. Open trades stay at XM with their stop loss and target. Double-click "Resume bots" to start again.'
