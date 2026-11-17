# Starts OUR OWN scratch SketchUp (hidden desktop, V-Ray loads) for cosmos_client.py "import". Prints its pid; stop it with Stop-Process -Id <pid>.
# Never touches the owner's open SketchUp: cosmos_client only imports into the importer whose process id is this one.
. 'A:\SKETCHUP\FurniMaker\review\hidden_desktop.ps1'
$exe = 'C:\Program Files\SketchUp\SketchUp 2026\SketchUp\SketchUp.exe'
$rb = Join-Path $PSScriptRoot 'cosmos_import_host.rb'
New-Item -ItemType Directory -Force 'A:\SKETCHUP\Cosmos\scratch' | Out-Null
Remove-Item 'A:\SKETCHUP\Cosmos\scratch\host_status.json' -ErrorAction SilentlyContinue
if (-not (Test-Path 'A:\SKETCHUP\Cosmos\scratch\cosmos_scratch.skp')) { Copy-Item (Join-Path $env:LOCALAPPDATA 'ArchitectAI\starter.skp') 'A:\SKETCHUP\Cosmos\scratch\cosmos_scratch.skp' }
Start-Hidden $exe ("-RubyStartup `"$rb`" `"A:\SKETCHUP\Cosmos\scratch\cosmos_scratch.skp`"")
