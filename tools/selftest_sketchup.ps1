# Fresh-launch test of the INSTALLED ARCHITECT AI extension in SketchUp 2026, repeated to prove restarts.
# Each run: stop any running engine, start SketchUp through the real launcher, check there is no Welcome
# screen, let the extension start the engine and test itself in the fresh startup model (never a saved or
# edited one), then SketchUp discards that test model, quits, and must stop the engine it started.
# Needs: SketchUp closed.
param([int]$Runs = 2, [switch]$Review, [string]$Intake, [string]$House, [string]$Flow, [int]$StepLimit = 0, [switch]$InjectStall, [string]$OneClick, [switch]$Models) # -Review: render the review package only; -Intake <drawing>: import + dump a CAD drawing only
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$result = Join-Path $repo 'tmp\selftest_result.json'

function Get-EngineProcess { # by command line: port owners are not always visible without elevation
  Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match '-m architect_engine\.server' }
}

# Read the result without locking it: the extension writes it while we poll (a locked read made its write fail).
function Read-Shared([string]$path) {
  $fs = [IO.File]::Open($path, 'Open', 'Read', [IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete)
  try { (New-Object IO.StreamReader($fs)).ReadToEnd() } finally { $fs.Dispose() }
}

# a zombie SketchUp (exited, a few hundred KB, held by a handle) cannot be closed and is ignored; a live one must be closed
if (Get-Process SketchUp -ErrorAction SilentlyContinue | Where-Object { $_.WorkingSet64 -gt 50MB }) { throw 'Close SketchUp first (save your work), then re-run.' }
New-Item -ItemType Directory -Force (Split-Path $result) | Out-Null

$failed = 0
foreach ($run in 1..$Runs) {
  Write-Host "`n=== Fresh launch $run of $Runs ===" -ForegroundColor Cyan
  foreach ($eng in @(Get-EngineProcess)) {
    Stop-Process -Id $eng.ProcessId -ErrorAction SilentlyContinue; "stopped running engine (pid $($eng.ProcessId)) so the extension must start its own"
  }
  Start-Sleep 1
  Remove-Item $result -ErrorAction SilentlyContinue
  $env:ARCHITECT_AI_SELFTEST = $result
  $env:ARCHITECT_AI_SELFTEST_QUIT = '1'
  $env:ARCHITECT_AI_FIXTURE_DXF = Join-Path $repo 'tests\fixtures\sample_plan.dxf'
  $env:ARCHITECT_ENGINE_TEST = '1' # inherited by the engine the extension starts: enables the test.slow job
  if ($Review) { $env:ARCHITECT_AI_REVIEW = '1' } else { Remove-Item Env:ARCHITECT_AI_REVIEW -ErrorAction SilentlyContinue }
  if ($Intake) { $env:ARCHITECT_AI_INTAKE = (Resolve-Path $Intake).Path } else { Remove-Item Env:ARCHITECT_AI_INTAKE -ErrorAction SilentlyContinue }
  if ($House) { $env:ARCHITECT_AI_HOUSE = (Resolve-Path $House).Path } else { Remove-Item Env:ARCHITECT_AI_HOUSE -ErrorAction SilentlyContinue }
  if ($Models) { $env:ARCHITECT_AI_MODELCHECK = '1' } else { Remove-Item Env:ARCHITECT_AI_MODELCHECK -ErrorAction SilentlyContinue } # model library check: index + one picture per model
  if ($Flow) { $env:ARCHITECT_AI_FLOW = [IO.Path]::GetFullPath([IO.Path]::Combine($PWD.Path, $Flow)) } else { Remove-Item Env:ARCHITECT_AI_FLOW -ErrorAction SilentlyContinue } # AI1: <base> of plan dump + profile
  # -StepLimit <s>: per-step watchdog in the extension (default 300 s); -InjectStall: proves the watchdog with a step that never finishes
  if ($StepLimit -gt 0) { $env:ARCHITECT_AI_STEP_LIMIT = "$StepLimit" } else { Remove-Item Env:ARCHITECT_AI_STEP_LIMIT -ErrorAction SilentlyContinue }
  if ($InjectStall) { $env:ARCHITECT_AI_INJECT_STALL = '1' } else { Remove-Item Env:ARCHITECT_AI_INJECT_STALL -ErrorAction SilentlyContinue }
  if ($OneClick) { $env:ARCHITECT_AI_ONECLICK = (Resolve-Path $OneClick).Path } else { Remove-Item Env:ARCHITECT_AI_ONECLICK -ErrorAction SilentlyContinue } # Upload DWG + build
  $started = Get-Date
  & (Join-Path $PSScriptRoot 'launch_sketchup.ps1') # the real launcher a user runs
  Remove-Item Env:ARCHITECT_AI_SELFTEST, Env:ARCHITECT_AI_SELFTEST_QUIT, Env:ARCHITECT_AI_FIXTURE_DXF, Env:ARCHITECT_ENGINE_TEST
  Remove-Item Env:ARCHITECT_AI_REVIEW, Env:ARCHITECT_AI_INTAKE, Env:ARCHITECT_AI_HOUSE, Env:ARCHITECT_AI_FLOW -ErrorAction SilentlyContinue
  Remove-Item Env:ARCHITECT_AI_STEP_LIMIT, Env:ARCHITECT_AI_INJECT_STALL, Env:ARCHITECT_AI_ONECLICK -ErrorAction SilentlyContinue

  # SketchUp may use more than one process while starting, so watch every SketchUp started by this run.
  $ours = { Get-Process SketchUp -ErrorAction SilentlyContinue | Where-Object StartTime -ge $started }
  $titles = @{}
  # 80 checks incl. PBR, eased edges and styling; a cold first launch ran just over 900 s. The AI flow suite grew past
  # 1500 s at AI7-M6 (60 of 63 steps done): it gets 3000 s; ARCHITECT_AI_DEADLINE overrides both.
  $limit = if ($env:ARCHITECT_AI_DEADLINE) { [int]$env:ARCHITECT_AI_DEADLINE } elseif ($Flow) { 3000 } else { 1500 }
  $deadline = (Get-Date).AddSeconds($limit)
  do {
    Start-Sleep -Seconds 1
    & $ours | ForEach-Object { if ($_.MainWindowTitle) { $titles[$_.MainWindowTitle] = $true } }
    $r = if (Test-Path $result) { try { Read-Shared $result | ConvertFrom-Json } catch { $null } }
  } until (($r -and $r.done) -or (Get-Date) -gt $deadline)

  $welcome = @($titles.Keys | Where-Object { $_ -match 'Welcome' }).Count -gt 0
  "Windows seen: $($titles.Keys -join ' | ')"
  if ($welcome) { Write-Host 'FAIL Welcome screen appeared' -ForegroundColor Red; $failed++ } else { 'PASS no Welcome screen; opened straight into a model' }
  if (-not $r) { Write-Host 'FAIL no result: extension did not load or test never started' -ForegroundColor Red; $failed++; continue }
  $r.steps | ForEach-Object { '{0,-4} {1,-28} {2}' -f ($(if ($_.ok) { 'PASS' } else { 'FAIL' })), $_.step, $_.detail }
  if ($r.load_error) { Write-Host "FAIL self-test did not load: $($r.load_error)" -ForegroundColor Red; $failed++ }
  elseif ($r.skipped) { Write-Host "SKIPPED: $($r.skipped)" -ForegroundColor Yellow; $failed++ }
  elseif (-not $r.done) { Write-Host "FAIL timed out (last known: $($r.current))" -ForegroundColor Red; $failed++ }
  elseif ($r.passed -ne $r.total) { $failed++ }
  "$($r.passed)/$($r.total) checks passed"

  $quitBy = (Get-Date).AddSeconds(60)
  while ((& $ours) -and (Get-Date) -lt $quitBy) { Start-Sleep 1 }
  if (& $ours) {
    # only what THIS run started: the test SketchUp (fresh test model, never the user's) and the engine it launched
    Write-Host 'FAIL SketchUp did not quit after the test: closing the test SketchUp and its engine' -ForegroundColor Red; $failed++
    & $ours | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep 2
    foreach ($eng in @(Get-EngineProcess)) { Stop-Process -Id $eng.ProcessId -ErrorAction SilentlyContinue }
    break
  }
  'PASS SketchUp quit cleanly'
  $engineBy = (Get-Date).AddSeconds(15) # the extension stops its engine on quit; allow it to finish exiting
  while ((Get-EngineProcess) -and (Get-Date) -lt $engineBy) { Start-Sleep 1 }
  if (Get-EngineProcess) { Write-Host 'FAIL engine started by the extension is still running after quit' -ForegroundColor Red; $failed++ }
  else { 'PASS engine stopped with SketchUp' }
}
if ($failed) { Write-Host "`n$failed failure(s)" -ForegroundColor Red; exit 1 }
Write-Host "`nAll $Runs fresh launches passed" -ForegroundColor Green
