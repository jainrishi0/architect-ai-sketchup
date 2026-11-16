# Creates the optional IFC environment (.venv-ifc) with a pinned IfcOpenShell.
# IfcOpenShell is LGPL-3.0 and free; nothing is purchased or activated. The
# core project keeps using the standard-library Python; only IFC export runs here.
$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
$venv = Join-Path $projectRoot ".venv-ifc"
$uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
if (-not $uv) { $uv = Join-Path $env:USERPROFILE ".local\bin\uv.exe" }
if (-not (Test-Path -LiteralPath $uv)) { throw "uv is required: https://docs.astral.sh/uv/" }
if (-not (Test-Path -LiteralPath (Join-Path $venv "Scripts\python.exe"))) { & $uv venv $venv --python 3.12 }
& $uv pip install --python (Join-Path $venv "Scripts\python.exe") "ifcopenshell==0.9.0.post1"
if ($LASTEXITCODE -ne 0) { throw "IfcOpenShell install failed." }
& (Join-Path $venv "Scripts\python.exe") -c "import ifcopenshell; print('IfcOpenShell', ifcopenshell.version)"
