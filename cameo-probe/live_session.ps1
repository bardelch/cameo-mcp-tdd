<#
.SYNOPSIS
  Runs the queued probes against a live Cameo in a safe order and zips the evidence.

.DESCRIPTION
  Start probe_shim.groovy inside Cameo first (shim/README.md). Then, in PowerShell:

    powershell -ExecutionPolicy Bypass -File .\live_session.ps1

  It asks for the shim's token, checks the shim, shows which project is open and asks you to confirm
  that it is disposable. Every probe runs in its own command, so a crash loses at most one result.
  P-PRJ-002, the only probe that SAVES the open project, runs last and only if you ask for it.
  Nothing is sent anywhere: the result is a zip file on this machine.

.PARAMETER Url
  Address of the probe shim.
.PARAMETER Repeat
  How often each probe runs. Evidence needs at least 2 to show that a result is stable.
.PARAMETER All
  Also repeat the 20 SysML probes that already gave stable results on 2026-12-27.
.PARAMETER Probe
  Run only these probes, for example -Probe P-DGM-005,P-VAL-002 (after a crash, or to repeat some).
  They run on the project that is open now; the UML part and P-PRJ-002's question are left out.
#>
[CmdletBinding()]
param(
    [string]$Url = 'http://127.0.0.1:18750/probe',
    [ValidateRange(1, 20)][int]$Repeat = 3,
    [string[]]$Probe = @(),
    [switch]$All
)

# Windows PowerShell 5.1 turns a program's error output into a terminating error under 'Stop', so this
# script checks exit codes itself. Keep this file ASCII: 5.1 reads it in the ANSI code page.
$ErrorActionPreference = 'Continue'

# The queue of 2026-12-27, most useful first: how a drawing is restored, then what the contract still guesses.
# Its first probe skips without SysML, which shows a wrong project at once. Probes that try wrong values, open
# a window or may keep Cameo busy after their time limit come last.
$QueuedProbes = @(
    'P-DGM-010', 'P-DGM-009', 'P-DGM-011', 'P-ELM-019', 'P-ELM-018', 'P-STR-003',
    'P-DGM-012', 'P-DGM-013', 'P-DGM-014', 'P-DGM-015', 'P-DGM-016', 'P-DGM-020',
    'P-ELM-015', 'P-ELM-016', 'P-ELM-017', 'P-STR-004', 'P-STR-005',
    'P-REL-005', 'P-REL-006', 'P-REL-007', 'P-STM-002',
    'P-DGM-017', 'P-DGM-018', 'P-DGM-019', 'P-DGM-022',
    'P-VAL-003', 'P-THR-003', 'P-DGM-021', 'P-DSP-002', 'P-GUI-002', 'P-VAL-004'
)
# Already run on 2026-12-27 (all stable) and waiting for review; repeated only with -All.
$SysmlProbes = @(
    'P-DGM-002', 'P-DGM-001', 'P-DGM-003', 'P-DGM-004',
    'P-ELM-014', 'P-REL-001', 'P-REL-002',
    'P-SPC-001', 'P-STR-001', 'P-STR-002', 'P-STM-001',
    'P-DGM-005', 'P-DGM-006', 'P-DGM-007', 'P-DGM-008', 'P-DSP-001',
    'P-REL-003', 'P-REL-004', 'P-VAL-001', 'P-VAL-002'
)
$UmlProbes = @('P-DGM-001')

$script:Rows = @()
$script:Python = $null
$script:Utf8 = New-Object System.Text.UTF8Encoding($false)

function Say([string]$Text, [string]$Color = 'Gray') { Write-Host $Text -ForegroundColor $Color }

function Find-Python {
    foreach ($candidate in @(@('py', '-3'), @('python'), @('python3'))) {
        if (-not (Get-Command $candidate[0] -ErrorAction SilentlyContinue)) { continue }
        $rest = @($candidate | Select-Object -Skip 1)
        & $candidate[0] @rest -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { return , $candidate }
    }
    return $null
}

# Runs the harness and returns its output lines; the exit code is in $script:Exit.
function Invoke-Harness([string[]]$Arguments) {
    $rest = @($script:Python | Select-Object -Skip 1) + @('-m', 'cameo_probe') + $Arguments
    $lines = @(& $script:Python[0] @rest 2>&1 | ForEach-Object { "$_" })
    $script:Exit = $LASTEXITCODE
    return , $lines
}

function Add-LogLine([string]$Text) {
    [System.IO.File]::AppendAllText($script:Log, $Text + [Environment]::NewLine, $script:Utf8)
}

function Read-Evidence([string]$Path) {
    if ($Path -and (Test-Path -LiteralPath $Path)) { return [System.IO.File]::ReadAllText($Path) }
    return ''
}

# Evidence is searched as text: ConvertFrom-Json refuses objects whose keys differ only in case.
function Find-Value([string]$Text, [string]$Key) {
    $m = [regex]::Match($Text, '"' + $Key + '": "((?:[^"\\]|\\.)*)"')
    if ($m.Success) { return $m.Groups[1].Value }
    return ''
}

function Invoke-Probe([string]$Id, [string]$Stage, [switch]$Quiet) {
    $out = Join-Path $script:Session $Stage
    $lines = Invoke-Harness @('run', '--url', $Url, '--probe', $Id, '--repeat', "$Repeat", '--out', $out)
    Add-LogLine ("[{0}] {1} (exit {2})" -f $Stage, $Id, $script:Exit)
    $lines | ForEach-Object { Add-LogLine "    $_" }
    $row = New-Object PSObject -Property @{ Stage = $Stage; Probe = $Id; Level = 'NO RESULT'; Stability = ''; Note = ''; Text = '' }
    foreach ($line in $lines) {
        $m = [regex]::Match($line, '^' + [regex]::Escape($Id) + '\s+(\S+)\s+(\S+)\s+(.+)$')
        if ($m.Success) {
            $row.Level = $m.Groups[1].Value; $row.Stability = $m.Groups[2].Value
            $row.Text = Read-Evidence $m.Groups[3].Value.Trim()
        }
    }
    if ($row.Level -eq 'NO RESULT') { $row.Note = [string]($lines | Select-Object -Last 1) }
    elseif ($row.Level -eq 'SKIPPED') { $row.Note = Find-Value $row.Text 'skipped_reason' }
    elseif ($row.Text -match '"left_state": true') { $row.Note = 'left something behind in the model' }
    elseif ($row.Level -eq 'INCONCLUSIVE') { $row.Note = 'failed or changed between runs' }
    $script:Rows += $row
    if (-not $Quiet) {
        $color = 'Yellow'
        if ($row.Level -like 'LIVE*' -and $row.Stability -eq 'stable') { $color = 'Green' }
        elseif ($row.Level -eq 'NO RESULT') { $color = 'Red' }
        Say ('  {0,-10} {1,-13} {2,-7} {3}' -f $Id, $row.Level, $row.Stability, $row.Note) $color
    }
    return $row
}

# P-SES-001 adds one element and cancels: when it works, Cameo answers and no session is stuck.
function Test-Healthy([string]$Stage) {
    $row = Invoke-Probe 'P-SES-001' $Stage -Quiet
    return ($row.Level -eq 'LIVE')
}

function Invoke-Stage([string]$Stage, [string[]]$Ids) {
    foreach ($id in $Ids) {
        $row = Invoke-Probe $id $Stage
        if ($Stage -eq 'sysml' -and $id -eq $Ids[0] -and $row.Level -eq 'SKIPPED') {
            Say 'This project has no SysML profile. Open a disposable SysML project and start again.' 'Red'
            return $false
        }
        if (($row.Level -eq 'NO RESULT' -or $row.Level -eq 'INCONCLUSIVE') -and -not (Test-Healthy $Stage)) {
            $left = @($Ids | Select-Object -Skip ([array]::IndexOf($Ids, $id)))
            if ($Stage -eq 'sysml' -and $left -notcontains 'P-GUI-001' -and $left -notcontains 'P-PRJ-002') { $left += 'P-GUI-001' }
            Say "Stopping: after $id Cameo no longer passes the basic check. Restart Cameo and the shim, then run:" 'Red'
            Say ('  powershell -ExecutionPolicy Bypass -File .\live_session.ps1 -Probe ' + ($left -join ',')) 'Red'
            return $false
        }
    }
    return $true
}

# Checks the shim, shows the open project and asks for confirmation. Returns the project's name, or $null.
function Confirm-Project([string]$Stage, [string]$Kind) {
    $lines = Invoke-Harness @('doctor', '--url', $Url, '--expect-project', 'yes')
    [System.IO.File]::WriteAllLines((Join-Path $script:Session "doctor-$Stage.txt"), [string[]]$lines, $script:Utf8)
    if ($script:Exit -ne 0) {
        Say 'The shim check failed:' 'Red'
        $lines | Where-Object { $_ -match '^FAIL|error' } | ForEach-Object { Say "  $_" 'Red' }
        Say '  Is probe_shim.groovy running, is the token right, and is a project open? See shim/README.md.' 'Red'
        return $null
    }
    Say ('  Shim check: ' + ($lines | Select-Object -Last 1)) 'Green'
    $row = Invoke-Probe 'P-ENV-001' $Stage -Quiet
    $name = Find-Value $row.Text 'projectName'
    if (-not $name) { Say '  Could not read the name of the open project.' 'Red'; return $null }
    Say "  Open project: $name   (needed: $Kind)" 'Cyan'
    Say '  The probes add elements and diagrams to it and remove them again.' 'Cyan'
    if ((Read-Host '  Is this a disposable project? Type yes to continue') -ne 'yes') { Say '  Stopped; no probe has changed it.'; return $null }
    if (-not (Test-Healthy $Stage)) { Say '  The basic session check (P-SES-001) failed, so nothing else will run.' 'Red'; return $null }
    return $name
}

function Write-Summary {
    $table = @('Stage  Probe      Level         Stable  Note', '-----  ---------  ------------  ------  ----')
    foreach ($r in $script:Rows) { $table += ('{0,-6} {1,-10} {2,-13} {3,-7} {4}' -f $r.Stage, $r.Probe, $r.Level, $r.Stability, $r.Note) }
    [System.IO.File]::WriteAllLines((Join-Path $script:Session 'summary.txt'), [string[]]$table, $script:Utf8)
}

# Replaces the home folder by ~ in every file, in its plain, JSON-escaped and forward-slash forms.
function Hide-HomeFolder {
    $userHome = [Environment]::GetFolderPath('UserProfile')
    if (-not $userHome -or $userHome.Length -lt 4) { return }
    $forms = @($userHome.Replace('\', '\\'), $userHome, $userHome.Replace('\', '/')) | Select-Object -Unique
    Get-ChildItem -LiteralPath $script:Session -Recurse | Where-Object { -not $_.PSIsContainer } | ForEach-Object {
        $old = [System.IO.File]::ReadAllText($_.FullName); $new = $old
        foreach ($form in $forms) { $new = [regex]::Replace($new, [regex]::Escape($form), '~', 'IgnoreCase') }
        if ($new -cne $old) { [System.IO.File]::WriteAllText($_.FullName, $new, $script:Utf8) }
    }
}

# ---------------------------------------------------------------------------------------------------
$tokenWasSet = [bool]$env:CAMEO_PROBE_TOKEN
$exitCode = 1
Push-Location -LiteralPath $PSScriptRoot
try {
    $script:Python = Find-Python
    if (-not $script:Python) { Say 'Python 3.10 or newer was not found (tried py, python and python3).' 'Red'; exit 2 }
    # "-Probe a,b" arrives as one string when the script is started with -File.
    $Probe = @($Probe | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim().ToUpperInvariant() } | Where-Object { $_ })
    if (-not $tokenWasSet) {
        $secret = Read-Host "Paste the token that probe_shim.groovy printed in Cameo" -AsSecureString
        $env:CAMEO_PROBE_TOKEN = (New-Object System.Net.NetworkCredential('', $secret)).Password.Trim()
    }
    $script:Session = Join-Path (Join-Path $PSScriptRoot 'evidence') ('session-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    New-Item -ItemType Directory -Force -Path $script:Session | Out-Null
    $script:Log = Join-Path $script:Session 'log.txt'
    Add-LogLine ('PowerShell {0}, {1} runs per probe' -f $PSVersionTable.PSVersion, $Repeat)

    try {
        if ($Probe.Count) {
            Say "`nChosen probes" 'White'
            if ($Probe -contains 'P-PRJ-002') { Say '  P-PRJ-002 SAVES the open project to its file.' 'Yellow' }
            if (Confirm-Project 'chosen' 'whatever these probes need') { [void](Invoke-Stage 'chosen' $Probe) }
        }
        else {
            Say "`nPart 1 of 4: a disposable SysML project" 'White'
            [void](Read-Host '  Open it in Cameo, then press Enter')
            $name = Confirm-Project 'sysml' 'SysML'
            $ids = $QueuedProbes
            if ($All) { $ids += $SysmlProbes }
            if ($name) { Say "  $($ids.Count) probes, $Repeat times each." }
            if ($name -and (Invoke-Stage 'sysml' $ids)) {
                Say "`nPart 2 of 4: what the user has open" 'White'
                [void](Read-Host '  In Cameo, open any diagram, select a shape in it and an element in the containment tree, then press Enter')
                [void](Invoke-Stage 'sysml' @('P-GUI-001'))

                Say "`nPart 3 of 4: saving (optional)" 'White'
                Say "  P-PRJ-002 SAVES the open project to its file, $Repeat times. Afterwards the file holds a leftover" 'Yellow'
                Say '  class named __probe_prj002__, until you save again.' 'Yellow'
                if ((Read-Host "  To run it, type the project's name ($name); press Enter to skip") -ceq $name) { [void](Invoke-Stage 'sysml' @('P-PRJ-002')) }
                else { Say '  Skipped.' }

                Say "`nPart 4 of 4: a disposable UML project, without SysML" 'White'
                if ((Read-Host '  Open it in Cameo and press Enter, or type skip') -ne 'skip') {
                    if (Confirm-Project 'uml' 'UML, without SysML') {
                        [void](Invoke-Stage 'uml' $UmlProbes)
                        if ($script:Rows[-1].Text -match '"sysml": true') {
                            $script:Rows[-1].Note = 'this project has SysML; run it again on one without'
                            Say ('  ' + $script:Rows[-1].Note) 'Yellow'
                        }
                    }
                }
            }
        }
    }
    finally {
        # Also after Ctrl+C or an error: whatever was recorded is kept and zipped.
        Write-Summary
        Hide-HomeFolder
        $zip = $script:Session + '.zip'
        Compress-Archive -Path (Join-Path $script:Session '*') -DestinationPath $zip -Force
        $asked = @($script:Rows | Where-Object { $_.Probe -ne 'P-ENV-001' -and $_.Probe -ne 'P-SES-001' })
        $good = @($asked | Where-Object { $_.Level -like 'LIVE*' -and $_.Stability -eq 'stable' -and -not $_.Note })
        Say ("`n{0} of {1} probes gave a stable result. Details: summary.txt in" -f $good.Count, $asked.Count) 'White'
        Say "  $zip"
        Say '  Look through it before you send it: it holds the name of the project and of its profiles.'
        if ($asked.Count -and $good.Count -eq $asked.Count) { $exitCode = 0 }
    }
}
finally {
    if (-not $tokenWasSet) { Remove-Item Env:CAMEO_PROBE_TOKEN -ErrorAction SilentlyContinue }
    Pop-Location
}
exit $exitCode
