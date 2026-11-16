param(
    [Parameter(Mandatory = $true)][string]$RunDirectory,
    [ValidateSet("2025", "2026")][string]$AutoCADVersion = "2025",
    [ValidateRange(30, 300)][int]$TimeoutSeconds = 120,
    [switch]$RetryFailures
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
$outputsRoot = [IO.Path]::GetFullPath((Join-Path $projectRoot "outputs"))
$runRoot = (Resolve-Path -LiteralPath $RunDirectory).Path
$outputsPrefix = $outputsRoot.TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
if (-not $runRoot.StartsWith($outputsPrefix, [StringComparison]::OrdinalIgnoreCase)) { throw "RunDirectory must be inside this project's outputs folder." }
$manifestPath = Join-Path $runRoot "manifest.json"
$reportPath = Join-Path $runRoot "dwg-export-report.json"
if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) { throw "Run manifest not found." }
if (Test-Path -LiteralPath $reportPath) { throw "Refusing to overwrite existing report: $reportPath" }
$coreConsole = Join-Path $env:ProgramFiles "Autodesk\AutoCAD $AutoCADVersion\accoreconsole.exe"
if (-not (Test-Path -LiteralPath $coreConsole -PathType Leaf)) { throw "AutoCAD $AutoCADVersion Core Console not found: $coreConsole" }
$sources = @(Get-ChildItem -LiteralPath $runRoot -File -Filter "*.dxf" | Sort-Object Name)
# The run manifest lists the sheets it generated; every one must have a DXF.
$expected = @((Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json).sheets).Count
if ($sources.Count -ne $expected) { throw "Expected $expected DXF sheets from the manifest; found $($sources.Count)." }

$logDir = Join-Path $runRoot "autocad-dwg-logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$stage = Join-Path $runRoot (".dwg-stage-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $stage -Force | Out-Null
$results = [Collections.Generic.List[object]]::new()
$fatalPattern = '(?i)FATAL ERROR|AutoCAD Error Aborting|Drawing file is not valid'

function Write-AtomicJson([string]$Path, $Value) {
    $temp = "$Path.$([guid]::NewGuid().ToString('N')).tmp"
    [IO.File]::WriteAllText($temp, (ConvertTo-Json -InputObject $Value -Depth 12) + "`n", [Text.UTF8Encoding]::new($false))
    if (Test-Path -LiteralPath $Path) {
        $backup = "$Path.$([guid]::NewGuid().ToString('N')).bak"
        [IO.File]::Replace($temp, $Path, $backup)
    } else { [IO.File]::Move($temp, $Path) }
}

function Read-DwgHeader([string]$Path) {
    $stream = [IO.File]::Open($Path, 'Open', 'Read', 'ReadWrite, Delete')
    try { $b = New-Object byte[] 6; if ($stream.Read($b, 0, 6) -ne 6) { return "" }; return [Text.Encoding]::ASCII.GetString($b) }
    finally { $stream.Dispose() }
}

foreach ($source in $sources) {
    $final = Join-Path $runRoot ($source.BaseName + ".dwg")
    if (Test-Path -LiteralPath $final) {
        $header = Read-DwgHeader $final
        $size = (Get-Item -LiteralPath $final).Length
        $ok = ($header -eq "AC1032" -and $size -gt 1024)
        $results.Add([pscustomobject]@{sheet=$source.BaseName; source=$source.Name; status=if ($ok) {"saved-header-valid-reused"} else {"failed-invalid-existing"}; header=$header; bytes=$size; reused=$true})
        continue
    }
    $candidate = Join-Path $stage ($source.BaseName + ".dwg")
    $scr = Join-Path $stage ($source.BaseName + ".scr")
    $log = Join-Path $logDir ($source.BaseName + ".log")
    if ((Test-Path -LiteralPath $log) -and -not $RetryFailures) {
        $previous = Get-Content -LiteralPath $log -Raw
        if ($previous -match $fatalPattern) {
            $results.Add([pscustomobject]@{sheet=$source.BaseName; source=$source.Name; status="failed-profile-setup"; exit_code=-1; timed_out=$false; header=""; bytes=0; log=(Split-Path $log -Leaf); reused=$false})
            continue
        }
    }
    # Native objects: the generator's AutoLISP rebuilds dimensions, hatches and tags before saving
    $native = Join-Path $runRoot ($source.BaseName + ".native.lsp")
    $load = if (Test-Path -LiteralPath $native) { @('(load "' + ($native.Replace('\', '/')) + '")') } else { @() }
    (@("FILEDIA", "0") + $load + @("_.SAVEAS", "2018", ('"' + $candidate + '"'), "_.QUIT")) | Set-Content -LiteralPath $scr -Encoding ASCII
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = $coreConsole; $start.WorkingDirectory = $runRoot
    [void]$start.ArgumentList.Add('/i'); [void]$start.ArgumentList.Add($source.FullName)
    [void]$start.ArgumentList.Add('/s'); [void]$start.ArgumentList.Add($scr)
    $start.UseShellExecute = $false; $start.RedirectStandardOutput = $true; $start.RedirectStandardError = $true
    $process = [Diagnostics.Process]::Start($start)
    $stdout = $process.StandardOutput.ReadToEndAsync(); $stderr = $process.StandardError.ReadToEndAsync()
    $done = $process.WaitForExit($TimeoutSeconds * 1000)
    if (-not $done) { $process.Kill(); $process.WaitForExit() }
    $logText = ($stdout.GetAwaiter().GetResult() + $stderr.GetAwaiter().GetResult()) -replace [char]0, ""
    [IO.File]::WriteAllText($log, $logText, [Text.UTF8Encoding]::new($false))
    $header = if (Test-Path -LiteralPath $candidate) { Read-DwgHeader $candidate } else { "" }
    $size = if ($header) { (Get-Item -LiteralPath $candidate).Length } else { 0 }
    $ok = ($done -and $process.ExitCode -eq 0 -and $header -eq "AC1032" -and $size -gt 1024 -and $logText -notmatch $fatalPattern -and
           ((-not (Test-Path -LiteralPath $native)) -or $logText -match "ARCHCAD_NATIVE_DONE"))
    if ($ok) { [IO.File]::Move($candidate, $final) }
    $results.Add([pscustomobject]@{sheet=$source.BaseName; source=$source.Name; status=if ($ok) {"saved-header-valid"} else {"failed"}; exit_code=if ($done) {$process.ExitCode} else {-1}; timed_out=(-not $done); header=$header; bytes=$size; log=(Split-Path $log -Leaf); reused=$false})
}

$saved = @($results | Where-Object { $_.status -like "saved-header-valid*" })
$manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
$known = @($manifest.outputs | ForEach-Object { $_.path.ToLowerInvariant() })
foreach ($item in $saved) {
    $file = Join-Path $runRoot ($item.sheet + ".dwg")
    $rel = [IO.Path]::GetFileName($file)
    $hash = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($rel.ToLowerInvariant() -notin $known) { $manifest.outputs += [pscustomobject]@{path=$rel; kind="dwg-acad2018"; size_bytes=(Get-Item $file).Length; sha256=$hash} }
    $item | Add-Member -NotePropertyName sha256 -NotePropertyValue $hash -Force
}
$manifest.validation.status = "partial"
$manifest.validation.checks += [pscustomobject]@{name="autocad-dwg-saveas-$AutoCADVersion"; passed=($saved.Count -eq $expected); level="autocad-core-console-saveas-and-format-header"; detail="$($saved.Count) of $expected DWGs saved by AutoCAD and have AC1032 headers; application reopen is not yet verified."}
Write-AtomicJson $manifestPath $manifest
$report = [ordered]@{schema_version=1; status=if ($saved.Count -eq 0) {"failed"} else {"partial"}; autocad_version=$AutoCADVersion; dwg_version="AC1032 / AutoCAD 2018"; files_expected=$expected; files_saved=$saved.Count; reopen_validation="not-run"; results=@($results); limitations=@("File creation and DWG version header were checked; files were not reopened in AutoCAD.", "PDF and IFC export are not included.", "This synthetic benchmark remains schematic and is not construction documentation.")}
Write-AtomicJson $reportPath $report
Write-Output "AutoCAD $AutoCADVersion saved $($saved.Count)/$expected DWGs (AC1032 header checked); reopen validation not run."
Write-Output "Report: $reportPath"
if ($saved.Count -ne $expected) { exit 1 }
