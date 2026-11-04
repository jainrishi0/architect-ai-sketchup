# Fresh-launch test of the INSTALLED ARCHITECT AI extension in SketchUp 2026, repeated to prove restarts.
# Each run: start SketchUp normally, watch for the Welcome screen, let the extension test itself in the
# fresh startup model (never a saved or edited one), then SketchUp discards that test model and quits.
# Needs: engine running (cd engine ; py -m architect_engine.server), SketchUp closed.
param([int]$Runs = 2)
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$result = Join-Path $repo 'tmp\selftest_result.json'

if (Get-Process SketchUp -ErrorAction SilentlyContinue) { throw 'Close SketchUp first (save your work), then re-run.' }
try { Invoke-RestMethod http://127.0.0.1:8765/health -TimeoutSec 5 | Out-Null }
catch { throw 'Engine not running. Start it: cd engine ; py -m architect_engine.server' }
New-Item -ItemType Directory -Force (Split-Path $result) | Out-Null

$failed = 0
foreach ($run in 1..$Runs) {
  Write-Host "`n=== Fresh launch $run of $Runs ===" -ForegroundColor Cyan
  Remove-Item $result -ErrorAction SilentlyContinue
  $env:ARCHITECT_AI_SELFTEST = $result
  $env:ARCHITECT_AI_SELFTEST_QUIT = '1'
  $env:ARCHITECT_AI_FIXTURE_DXF = Join-Path $repo 'tests\fixtures\sample_plan.dxf'
  $started = Get-Date
  & (Join-Path $PSScriptRoot 'launch_sketchup.ps1') # the real launcher a user runs
  Remove-Item Env:ARCHITECT_AI_SELFTEST, Env:ARCHITECT_AI_SELFTEST_QUIT, Env:ARCHITECT_AI_FIXTURE_DXF
  # SketchUp may use more than one process while starting, so watch every SketchUp started by this run.
  $ours = { Get-Process SketchUp -ErrorAction SilentlyContinue | Where-Object StartTime -ge $started }
  $titles = @{}
  $deadline = (Get-Date).AddSeconds(240)
  do {
    Start-Sleep -Seconds 1
    & $ours | ForEach-Object { if ($_.MainWindowTitle) { $titles[$_.MainWindowTitle] = $true } }
    $r = if (Test-Path $result) { try { Get-Content $result -Raw | ConvertFrom-Json } catch { $null } }
  } until (($r -and $r.done) -or (Get-Date) -gt $deadline)

  $welcome = @($titles.Keys | Where-Object { $_ -match 'Welcome' }).Count -gt 0
  "Windows seen: $($titles.Keys -join ' | ')"
  if ($welcome) { Write-Host 'FAIL Welcome screen appeared' -ForegroundColor Red; $failed++ } else { 'PASS no Welcome screen; opened straight into a model' }
  if (-not $r) { Write-Host 'FAIL no result: extension did not load or test never started' -ForegroundColor Red; $failed++; continue }
  $r.steps | ForEach-Object { '{0,-4} {1,-24} {2}' -f ($(if ($_.ok) { 'PASS' } else { 'FAIL' })), $_.step, $_.detail }
  if ($r.skipped) { Write-Host "SKIPPED: $($r.skipped)" -ForegroundColor Yellow; $failed++ }
  elseif (-not $r.done) { Write-Host 'FAIL timed out' -ForegroundColor Red; $failed++ }
  elseif ($r.passed -ne $r.total) { $failed++ }
  "$($r.passed)/$($r.total) checks passed"

  $quitBy = (Get-Date).AddSeconds(60)
  while ((& $ours) -and (Get-Date) -lt $quitBy) { Start-Sleep 1 }
  if (& $ours) { Write-Host 'FAIL SketchUp did not quit after the test' -ForegroundColor Red; $failed++; break }
  'PASS SketchUp quit cleanly'
}
if ($failed) { Write-Host "`n$failed failure(s)" -ForegroundColor Red; exit 1 }
Write-Host "`nAll $Runs fresh launches passed" -ForegroundColor Green
