# AI13: one-click setup check for ARCHITECT AI on Windows. It finds what is already installed and reports what is
# missing; it never installs, downloads or replaces anything (anything missing needs the owner's approval first).
#   powershell -ExecutionPolicy Bypass -File tools\setup_check.ps1
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$rows = @()
function Row($name, $ok, $detail) { $script:rows += [pscustomobject]@{ Check = $name; OK = $ok; Detail = $detail } }

$su = Get-ChildItem 'C:\Program Files\SketchUp' -Directory -ErrorAction SilentlyContinue | Where-Object Name -like 'SketchUp 20*' | Sort-Object Name | Select-Object -Last 1
Row 'SketchUp' ([bool]$su) ($(if ($su) { $su.FullName } else { 'not found in C:\Program Files\SketchUp' }))
$plugins = Join-Path $env:APPDATA 'SketchUp\SketchUp 2026\SketchUp\Plugins'
Row 'ARCHITECT AI extension' (Test-Path (Join-Path $plugins 'architect_ai.rb')) "$plugins (install: py tools\build_rbz.py --install)"
$py = Join-Path $root 'engine\.venv\Scripts\python.exe'
Row 'Engine Python environment' (Test-Path $py) $py
if (Test-Path $py) {
  $h = & $py -c "import json,sys; sys.path.insert(0, r'$root\engine'); from architect_engine import health; print(json.dumps(health.run()))" 2>$null
  if ($h) {
    foreach ($c in ($h | ConvertFrom-Json).checks) { Row $c.check $c.ok ("$($c.detail) $($c.fix)".Trim()) }
  } else { Row 'Engine health' $false 'the engine could not be imported' }
}
$ollama = Get-Command ollama -ErrorAction SilentlyContinue
Row 'Ollama command' ([bool]$ollama) ($(if ($ollama) { $ollama.Source } else { 'not on PATH (local AI features say so; the rest work)' }))
$blender = Get-ChildItem 'C:\Program Files\Blender Foundation' -Directory -ErrorAction SilentlyContinue | Sort-Object Name | Select-Object -Last 1
Row 'Blender (photoreal render)' ([bool]$blender) ($(if ($blender) { $blender.FullName } else { 'not found: the Photoreal render button needs it' }))
$rows | Format-Table -AutoSize -Wrap
$missing = @($rows | Where-Object { -not $_.OK })
if ($missing.Count) { "{0} item(s) need attention. Nothing was installed or changed." -f $missing.Count } else { 'Everything ARCHITECT AI uses is present. Nothing was installed or changed.' }
