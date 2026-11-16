#Requires -Version 7.0
# Reopens every exported DWG in AutoCAD Core Console, compares its entity and
# layer counts with the independently parsed DXF, and plots it to a scaled A3
# PDF plus a PNG preview. A sheet passes only when the reopen counts match, the
# PDF has a valid header and the PNG preview carries ink (blank plots fail).
param(
    [Parameter(Mandatory = $true)][string]$RunDirectory,
    [ValidateSet("2025", "2026")][string]$AutoCADVersion = "2025",
    [ValidateRange(30, 600)][int]$TimeoutSeconds = 180,
    [double]$MinInk = 0.002
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
$outputsRoot = [IO.Path]::GetFullPath((Join-Path $projectRoot "outputs"))
$runRoot = (Resolve-Path -LiteralPath $RunDirectory).Path
$outputsPrefix = $outputsRoot.TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
if (-not $runRoot.StartsWith($outputsPrefix, [StringComparison]::OrdinalIgnoreCase)) { throw "RunDirectory must be inside this project's outputs folder." }

$manifestPath = Join-Path $runRoot "manifest.json"
$dxfReportPath = Join-Path $runRoot "validation-report.json"
$dwgReportPath = Join-Path $runRoot "dwg-export-report.json"
$reportPath = Join-Path $runRoot "autocad-verify-report.json"
foreach ($p in $manifestPath, $dxfReportPath, $dwgReportPath) { if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { throw "Required file missing: $p" } }
if (Test-Path -LiteralPath $reportPath) { throw "Refusing to overwrite existing report: $reportPath" }
$coreConsole = Join-Path $env:ProgramFiles "Autodesk\AutoCAD $AutoCADVersion\accoreconsole.exe"
if (-not (Test-Path -LiteralPath $coreConsole -PathType Leaf)) { throw "AutoCAD $AutoCADVersion Core Console not found: $coreConsole" }
$lisp = (Join-Path $PSScriptRoot "autocad\archcad_verify_plot.lsp") -replace '\\', '/'

# Expected counts come from the independent DXF parse, not from AutoCAD.
$expected = @{}
foreach ($r in (Get-Content -LiteralPath $dxfReportPath -Raw -Encoding UTF8 | ConvertFrom-Json).results) {
    $expected[[IO.Path]::GetFileNameWithoutExtension($r.path)] = $r
}
# After the native step a DWG differs from its DXF by exactly what native.json says was replaced.
$native = @{}
$nativePath = Join-Path $runRoot "native.json"
if (Test-Path -LiteralPath $nativePath) {
    $nativeDoc = Get-Content -LiteralPath $nativePath -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($p in $nativeDoc.sheets.PSObject.Properties) { $native[$p.Name] = $p.Value }
}
$dwgs = @((Get-Content -LiteralPath $dwgReportPath -Raw -Encoding UTF8 | ConvertFrom-Json).results | Where-Object { $_.status -like "saved-header-valid*" })
if ($dwgs.Count -eq 0) { throw "No exported DWGs to verify." }

$pdfDir = Join-Path $runRoot "pdf"
$logDir = Join-Path $runRoot "autocad-verify-logs"
# AutoCAD's plot driver fails silently past MAX_PATH (260), so staged names stay short.
$stage = Join-Path $runRoot (".vs-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Path $pdfDir, $logDir, $stage -Force | Out-Null
$env:PYTHONPATH = Join-Path $projectRoot "src"
$results = [Collections.Generic.List[object]]::new()

function Write-AtomicJson([string]$Path, $Value) {
    $temp = "$Path.$([guid]::NewGuid().ToString('N')).tmp"
    [IO.File]::WriteAllText($temp, (ConvertTo-Json -InputObject $Value -Depth 12) + "`n", [Text.UTF8Encoding]::new($false))
    if (Test-Path -LiteralPath $Path) { [IO.File]::Replace($temp, $Path, "$Path.$([guid]::NewGuid().ToString('N')).bak") } else { [IO.File]::Move($temp, $Path) }
}

try {
    $index = 0
    foreach ($item in $dwgs) {
        $sheet = $item.sheet
        $dwg = Join-Path $runRoot "$sheet.dwg"
        # Core Console works on a staged copy, so the delivered DWG is never touched.
        $index++; $short = "s$index"
        $work = Join-Path $stage "$short.dwg"
        Copy-Item -LiteralPath $dwg -Destination $work
        $pdf = Join-Path $stage "$short.pdf"; $png = Join-Path $stage "$short.png"
        $scr = Join-Path $stage "$short.scr"; $log = Join-Path $logDir "$sheet.log"
        if ($png.Length -ge 250) { throw "Run folder path is too long for AutoCAD plotting ($($png.Length) chars): move the project to a shorter path." }
        @("(load `"$lisp`")", "(archcad-plot `"$($pdf -replace '\\','/')`" `"$($png -replace '\\','/')`")", "_.QUIT", "_Y") |
            Set-Content -LiteralPath $scr -Encoding ASCII

        $start = [Diagnostics.ProcessStartInfo]::new($coreConsole)
        foreach ($a in "/i", $work, "/s", $scr, "/l", "en-US") { [void]$start.ArgumentList.Add($a) }
        $start.WorkingDirectory = $stage; $start.UseShellExecute = $false
        $start.RedirectStandardOutput = $true; $start.RedirectStandardError = $true
        $process = [Diagnostics.Process]::Start($start)
        $stdout = $process.StandardOutput.ReadToEndAsync(); $stderr = $process.StandardError.ReadToEndAsync()
        $done = $process.WaitForExit($TimeoutSeconds * 1000)
        if (-not $done) { $process.Kill($true); $process.WaitForExit() }
        $logText = ($stdout.GetAwaiter().GetResult() + $stderr.GetAwaiter().GetResult()) -replace [char]0, ""
        [IO.File]::WriteAllText($log, $logText, [Text.UTF8Encoding]::new($false))

        $problems = [Collections.Generic.List[string]]::new()
        if (-not $done) { $problems.Add("timed out after $TimeoutSeconds s") }
        $m = [regex]::Match($logText, 'ARCHCAD_REOPEN entities=(\d+) layers=(\d+) extents=(\d+)x(\d+) scale=1:(\d+)')
        $want = $expected[$sheet]
        $entities = $layers = $scale = $null
        if (-not $m.Success) { $problems.Add("AutoCAD did not report reopen counts") }
        else {
            $entities = [int]$m.Groups[1].Value; $layers = [int]$m.Groups[2].Value; $scale = [int]$m.Groups[5].Value
            if (-not $want) { $problems.Add("no independent DXF parse to compare with") }
            else {
                $nat = $native[$sheet]
                $wantEntities = if ($nat) { [int]$nat.entities } else { [int]$want.entity_count }
                $added = if ($nat) { @($nat.layers_added | Where-Object { $_ -notin @($want.layers) }).Count } else { 0 }
                $wantLayers = @($want.layers).Count + $added
                if ($entities -ne $wantEntities) { $problems.Add("entity count $entities != expected $wantEntities") }
                if ($layers -ne $wantLayers) { $problems.Add("layer count $layers != expected $wantLayers") }
                if ($nat) {
                    $t = [regex]::Match($logText, 'dims=(\d+) hatches=(\d+) inserts=(\d+)')
                    if (-not $t.Success) { $problems.Add("AutoCAD did not report native object counts") }
                    elseif ([int]$t.Groups[1].Value -ne [int]$nat.dimensions -or [int]$t.Groups[2].Value -ne [int]$nat.hatches -or [int]$t.Groups[3].Value -ne [int]$nat.inserts) {
                        $problems.Add("native dims/hatches/inserts $($t.Groups[1].Value)/$($t.Groups[2].Value)/$($t.Groups[3].Value) != expected $($nat.dimensions)/$($nat.hatches)/$($nat.inserts)")
                    }
                }
            }
        }
        if ($logText -notmatch 'ARCHCAD_PLOT_DONE') { $problems.Add("plot did not complete") }
        $pdfHeader = ""
        if (Test-Path -LiteralPath $pdf) { $pdfHeader = [Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($pdf), 0, 5) }
        if ($pdfHeader -ne "%PDF-" -or (Get-Item -LiteralPath $pdf -ErrorAction SilentlyContinue).Length -lt 1024) { $problems.Add("PDF missing or invalid") }
        $ink = $null
        if (Test-Path -LiteralPath $png) {
            $inkJson = & python -m archcad.cli check-png $png --min-ink $MinInk
            $ink = $inkJson | ConvertFrom-Json
            if (-not $ink.passed) { $problems.Add("PNG preview is blank or unreadable (ink $($ink.ink_fraction))") }
        } else { $problems.Add("PNG preview missing") }

        $ok = $problems.Count -eq 0
        if ($ok) {
            Move-Item -LiteralPath $pdf -Destination (Join-Path $pdfDir "$sheet.pdf") -Force
            Move-Item -LiteralPath $png -Destination (Join-Path $pdfDir "$sheet.png") -Force
        }
        $results.Add([pscustomobject]@{
            sheet = $sheet; passed = $ok; problems = @($problems)
            reopen_entities = $entities; reopen_layers = $layers
            dxf_entities = if ($want) { [int]$want.entity_count } else { $null }
            plot_scale = if ($scale) { "1:$scale" } else { $null }; paper = "ISO A3 landscape/portrait, monochrome.ctb"
            ink_fraction = if ($ink) { $ink.ink_fraction } else { $null }
            pdf = if ($ok) { "pdf/$sheet.pdf" } else { $null }; log = "autocad-verify-logs/$sheet.log"
        })
        Write-Output ("{0,-22} {1}  entities {2}/{3}  scale {4}  {5}" -f $sheet, $(if ($ok) { "PASS" } else { "FAIL" }), $entities, $(if ($want) { $want.entity_count }), $(if ($scale) { "1:$scale" }), ($problems -join "; "))
    }
} finally {
    Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue
}

$passed = @($results | Where-Object passed)
$manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
$known = @($manifest.outputs | ForEach-Object { $_.path.ToLowerInvariant() })
foreach ($r in $passed) {
    $file = Join-Path $runRoot $r.pdf
    if ($r.pdf.ToLowerInvariant() -notin $known) {
        $manifest.outputs += [pscustomobject]@{path = $r.pdf; kind = "pdf-a3-plot"; size_bytes = (Get-Item $file).Length; sha256 = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant() }
    }
}
$manifest.validation.checks += [pscustomobject]@{
    name = "autocad-$AutoCADVersion-dwg-reopen-and-pdf-plot"; passed = ($passed.Count -eq $results.Count)
    level = "autocad-core-console-reopen-count-match-and-plot"
    detail = "$($passed.Count) of $($results.Count) DWGs reopened in AutoCAD with entity and layer counts matching the independent DXF parse, and plotted to non-blank scaled PDFs."
}
Write-AtomicJson $manifestPath $manifest
Write-AtomicJson $reportPath ([ordered]@{
    schema_version = 1; status = if ($passed.Count -eq $results.Count) { "passed" } else { "failed" }
    autocad_version = $AutoCADVersion; sheets_checked = $results.Count; sheets_passed = $passed.Count; min_ink = $MinInk
    results = @($results)
    limitations = @("Counts and plot output prove the DWG reopens and plots; they do not prove drafting quality or code compliance.", "PNG ink coverage detects blank plots, not misplaced content; review the PDFs visually.")
})
Write-Output "Verified $($passed.Count)/$($results.Count) DWGs; PDFs in $pdfDir"
Write-Output "Report: $reportPath"
if ($passed.Count -ne $results.Count) { exit 1 }
