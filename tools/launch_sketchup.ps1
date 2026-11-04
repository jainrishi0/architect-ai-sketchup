# ARCHITECT AI launcher: opens SketchUp 2026 straight into a new Untitled model from your default
# template - no Welcome screen.
# It opens a read-only starter copy of the template; the extension swaps it for File > New at once,
# so no existing project is ever opened or overwritten.
$ErrorActionPreference = 'Stop'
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

# The AI engine is started (and restarted after a crash) by the extension's engine supervisor.

Start-Process $exe -ArgumentList "`"$starter`""
