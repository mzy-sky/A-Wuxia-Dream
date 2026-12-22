# run_lan_test.ps1 - headless two-process LAN test orchestrator for the Wuxia game.
#
# Usage (from anywhere):
#   powershell -NoProfile -ExecutionPolicy Bypass -File tests\run_lan_test.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File tests\run_lan_test.ps1 -Godot "C:\path\to\godot.exe" -KeepLogs
#
# Spawns: host, client, reject (full room), busyhost (port in use), timeout (host gone).
# Marker files under %TEMP%\wuxia_lan_test_<guid> keep the two processes in step.
# Exit code 0 only when all five processes exit 0 and print RESULT: PASS.
param(
    [string]$Godot = '',
    [int]$TimeoutSec = 150,
    [switch]$KeepLogs
)

$ErrorActionPreference = 'Stop'
$script:ProjectDir = Split-Path -Parent $PSScriptRoot
$script:TestScript = 'res://tests/test_lan.gd'
$script:RunDir = Join-Path $env:TEMP ('wuxia_lan_test_' + [Guid]::NewGuid().ToString('N'))
$script:GodotPath = ''
$script:OrchestrationError = $null
$script:Runs = New-Object System.Collections.ArrayList

function Resolve-GodotPath {
    param([string]$Requested)
    if ($Requested -and $Requested.Trim() -ne '') {
        if (Test-Path -LiteralPath $Requested -PathType Leaf) { return (Resolve-Path -LiteralPath $Requested).Path }
        throw ('Godot executable not found: ' + $Requested)
    }
    $candidates = @()
    if ($env:GODOT_BIN) { $candidates += $env:GODOT_BIN }
    foreach ($c in $candidates) {
        if ($c -and (Test-Path -LiteralPath $c -PathType Leaf)) { return (Resolve-Path -LiteralPath $c).Path }
    }
    $cmd = Get-Command godot -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source) { return $cmd.Source }
    throw ('Godot executable not found. Pass -Godot <path> or set GODOT_BIN. Tried: ' + ($candidates -join '; '))
}

function Start-Role {
    param([string]$Role)
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $script:GodotPath
    $psi.Arguments = '--headless --path "' + $script:ProjectDir + '" --script ' + $script:TestScript + ' -- --role=' + $Role + ' --run-dir="' + $script:RunDir + '"'
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.StandardOutputEncoding = [System.Text.Encoding]::UTF8
    $psi.StandardErrorEncoding = [System.Text.Encoding]::UTF8
    $proc = [System.Diagnostics.Process]::Start($psi)
    $outTask = $proc.StandardOutput.ReadToEndAsync()
    $errTask = $proc.StandardError.ReadToEndAsync()
    $run = [pscustomobject]@{
        Role = $Role; Process = $proc; OutTask = $outTask; ErrTask = $errTask;
        Completed = $false; ExitCode = $null; Out = ''; Err = ''
    }
    [void]$script:Runs.Add($run)
    return $run
}

function Complete-Role {
    param($Run, [int]$WaitMs = 5000)
    if ($Run.Completed) { return }
    if (-not $Run.Process.HasExited) {
        if (-not $Run.Process.WaitForExit($WaitMs)) {
            try { $Run.Process.Kill() } catch { }
            try { $Run.Process.WaitForExit(3000) | Out-Null } catch { }
        }
    }
    try { [void]$Run.OutTask.Wait(5000) } catch { }
    try { [void]$Run.ErrTask.Wait(5000) } catch { }
    try { $Run.Out = $Run.OutTask.Result } catch { $Run.Out = '' }
    try { $Run.Err = $Run.ErrTask.Result } catch { $Run.Err = '' }
    try { $Run.ExitCode = $Run.Process.ExitCode } catch { $Run.ExitCode = $null }
    $Run.Completed = $true
    try {
        Set-Content -LiteralPath (Join-Path $script:RunDir ($Run.Role + '.out.txt')) -Value $Run.Out -Encoding UTF8
        Set-Content -LiteralPath (Join-Path $script:RunDir ($Run.Role + '.err.txt')) -Value $Run.Err -Encoding UTF8
    } catch { }
}

function Wait-Marker {
    param([string]$Name, [int]$TimeoutSec = 30, [object[]]$Watch = @())
    $path = Join-Path $script:RunDir $Name
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (Test-Path -LiteralPath $path) { return $true }
        foreach ($p in $Watch) {
            if ($null -ne $p -and $p.HasExited) { return $false }
        }
        Start-Sleep -Milliseconds 100
    }
    return $false
}

function Write-Marker {
    param([string]$Name)
    Set-Content -LiteralPath (Join-Path $script:RunDir $Name) -Value '1' -Encoding ASCII
}

Write-Host ('=== WUXIA LAN TEST ===')
Write-Host ('project: ' + $script:ProjectDir)
New-Item -ItemType Directory -Path $script:RunDir -Force | Out-Null
Write-Host ('run dir: ' + $script:RunDir)

$hostRun = $null
$clientRun = $null
$busyRun = $null
$rejectRun = $null
$timeoutRun = $null

try {
    $script:GodotPath = Resolve-GodotPath -Requested $Godot
    Write-Host ('godot:   ' + $script:GodotPath)

    # 1) host starts the room
    $hostRun = Start-Role 'host'
    if (-not (Wait-Marker -Name 'host_ready' -TimeoutSec 40 -Watch @($hostRun.Process))) {
        throw 'host_ready marker not seen (host failed to start hosting)'
    }

    # 2) a second host must fail cleanly because port 28777 is in use
    $busyRun = Start-Role 'busyhost'
    if (-not $busyRun.Process.WaitForExit(30000)) { throw 'busyhost did not exit within 30s' }
    Complete-Role -Run $busyRun -WaitMs 3000

    # 3) client discovers the room, joins, syncs, readies, battles
    $clientRun = Start-Role 'client'
    if (-not (Wait-Marker -Name 'guest_joined' -TimeoutSec 60 -Watch @($hostRun.Process, $clientRun.Process))) {
        throw 'guest_joined marker not seen (client discovery/join failed)'
    }

    # 4) a third player attempts to join while the room is full -> rpc_rejected
    $rejectRun = Start-Role 'reject'
    if (-not $rejectRun.Process.WaitForExit(30000)) { throw 'reject probe did not exit within 30s' }
    Complete-Role -Run $rejectRun -WaitMs 3000
    Write-Marker -Name 'reject_done'

    # 5) wait for host + client to finish the two battles, disconnects and 2nd discovery
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if ($hostRun.Process.HasExited -and $clientRun.Process.HasExited) { break }
        Start-Sleep -Milliseconds 100
    }
    if (-not $hostRun.Process.HasExited) { throw ('host process did not exit within ' + $TimeoutSec + 's') }
    if (-not $clientRun.Process.HasExited) { throw ('client process did not exit within ' + $TimeoutSec + 's') }
    Complete-Role -Run $hostRun -WaitMs 5000
    Complete-Role -Run $clientRun -WaitMs 5000

    # 6) after the host is gone, a late join must time out (~5s) and clean up
    Start-Sleep -Milliseconds 400
    $timeoutRun = Start-Role 'timeout'
    if (-not $timeoutRun.Process.WaitForExit(30000)) { throw 'timeout probe did not exit within 30s' }
    Complete-Role -Run $timeoutRun -WaitMs 3000
} catch {
    $script:OrchestrationError = $_.Exception.Message
    Write-Host ('ORCHESTRATION ERROR: ' + $script:OrchestrationError)
}

# Stop anything left running, then collect all output.
foreach ($r in $script:Runs) {
    if (-not $r.Process.HasExited) {
        try { $r.Process.Kill() } catch { }
    }
}
foreach ($r in $script:Runs) { Complete-Role -Run $r -WaitMs 3000 }

Write-Host ''
Write-Host '=== PROCESS LOGS ==='
foreach ($r in $script:Runs) {
    Write-Host ('')
    Write-Host ('--- ' + $r.Role + ' (exit=' + $r.ExitCode + ') ---')
    Write-Host $r.Out
    if ($r.Err -and $r.Err.Trim() -ne '') {
        Write-Host ('--- ' + $r.Role + ' STDERR ---')
        Write-Host $r.Err
    }
}

Write-Host ''
Write-Host '=== SUMMARY ==='
$expected = @('host', 'client', 'reject', 'busyhost', 'timeout')
$allOk = $true
foreach ($role in $expected) {
    $found = $null
    foreach ($r in $script:Runs) { if ($r.Role -eq $role) { $found = $r } }
    if ($null -eq $found) {
        Write-Host ('  ' + $role.PadRight(9) + ' MISSING')
        $allOk = $false
        continue
    }
    $passed = ($found.ExitCode -eq 0) -and ($found.Out -match 'RESULT: PASS')
    $state = 'FAIL'
    if ($passed) { $state = 'OK' }
    Write-Host ('  ' + $role.PadRight(9) + ' exit=' + $found.ExitCode + ' ' + $state)
    if (-not $passed) { $allOk = $false }
}
if ($script:OrchestrationError) {
    Write-Host ('  orchestration: FAIL - ' + $script:OrchestrationError)
    $allOk = $false
}

if ($KeepLogs) {
    Write-Host ('logs kept: ' + $script:RunDir)
} else {
    try { Remove-Item -LiteralPath $script:RunDir -Recurse -Force -ErrorAction SilentlyContinue } catch { }
}

if ($allOk) { Write-Host 'LAN TEST: PASS'; exit 0 }
Write-Host 'LAN TEST: FAIL'
exit 1
