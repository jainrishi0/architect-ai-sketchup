# ARCHITECT AI launcher: starts the local AI engine (if not already running) and opens SketchUp 2026
# straight into a new Untitled model from your default template - no Welcome screen.
# It opens a read-only starter copy of the template; the extension swaps it for File > New at once,
# so no existing project is ever opened or overwritten.
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$exe = 'C:\Program Files\SketchUp\SketchUp 2026\SketchUp\SketchUp.exe'
$starter = Join-Path $env:LOCALAPPDATA 'ArchitectAI\starter.skp'
$fallback = 'C:\Program Files\SketchUp\SketchUp 2026\SketchUp\Resources\en-US\Templates\Temp03a - Arch.skp'

if (-not (Test-Path $starter)) {
  $prefs = "$env:LOCALAPPDATA\SketchUp\SketchUp 2026\SketchUp\PrivatePreferences.json"
  $tpl = try { (Get-Content $prefs -Raw | ConvertFrom-Json).'This Computer Only'.Preferences.DefaultTemplate26 } catch { $null }
  if (-not $tpl -or -not (Test-Path $tpl)) { $tpl = $fallback }
  New-Item -ItemType Directory -Force (Split-Path $starter) | Out-Null
  Copy-Item $tpl $starter
}
# Not read-only: SketchUp shows a blocking "File is Read-Only" popup for read-only files.
# The starter is ARCHITECT AI's own file and is replaced by File > New immediately, so nothing edits it.
if ((Get-Item $starter).IsReadOnly) { Set-ItemProperty $starter -Name IsReadOnly -Value $false }

try { Invoke-RestMethod http://127.0.0.1:8765/health -TimeoutSec 2 | Out-Null }
catch { Start-Process py -ArgumentList '-m', 'architect_engine.server' -WorkingDirectory (Join-Path $repo 'engine') -WindowStyle Hidden }

Start-Process $exe -ArgumentList "`"$starter`""
