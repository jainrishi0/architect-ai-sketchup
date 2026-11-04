# Starts SketchUp 2026 with the INSTALLED ARCHITECT AI extension in self-test mode and reports the result.
# The test only runs in SketchUp's new empty model, so it never changes saved work.
# Needs: engine running (cd engine ; py -m architect_engine.server), SketchUp closed.
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$sketchup = 'C:\Program Files\SketchUp\SketchUp 2026\SketchUp\SketchUp.exe'
$result = Join-Path $repo 'tmp\selftest_result.json'

if (Get-Process SketchUp -ErrorAction SilentlyContinue) { throw 'Close SketchUp first (save your work), then re-run.' }
try { Invoke-RestMethod http://127.0.0.1:8765/health -TimeoutSec 5 | Out-Null }
catch { throw 'Engine not running. Start it: cd engine ; py -m architect_engine.server' }

New-Item -ItemType Directory -Force (Split-Path $result) | Out-Null
Remove-Item $result -ErrorAction SilentlyContinue
$env:ARCHITECT_AI_SELFTEST = $result
$env:ARCHITECT_AI_FIXTURE_DXF = Join-Path $repo 'tests\fixtures\sample_plan.dxf'
Start-Process $sketchup
Remove-Item Env:ARCHITECT_AI_SELFTEST, Env:ARCHITECT_AI_FIXTURE_DXF

Write-Host 'SketchUp starting; waiting up to 240 s for the self-test...'
$deadline = (Get-Date).AddSeconds(240)
do {
  Start-Sleep -Seconds 3
  $r = if (Test-Path $result) { try { Get-Content $result -Raw | ConvertFrom-Json } catch { $null } }
} until (($r -and $r.done) -or (Get-Date) -gt $deadline)

if (-not $r) { throw 'No result: the extension did not load or the test never started.' }
$r.steps | ForEach-Object { '{0,-4} {1,-24} {2}' -f ($(if ($_.ok) { 'PASS' } else { 'FAIL' })), $_.step, $_.detail }
if ($r.skipped) { Write-Host "SKIPPED: $($r.skipped)" -ForegroundColor Yellow; exit 1 }
if (-not $r.done) { Write-Host 'TIMED OUT before finishing' -ForegroundColor Red; exit 1 }
Write-Host "$($r.passed)/$($r.total) passed" -ForegroundColor ($(if ($r.passed -eq $r.total) { 'Green' } else { 'Red' }))
if ($r.passed -ne $r.total) { exit 1 }
