param(
    [Parameter(Mandatory)] [string]$Name,   # test name; files go to outputs\yqarch-test
    [Parameter(Mandatory)] [string]$Body,   # script lines fed to AutoCAD (one input per line)
    [int]$Timeout = 120
)
# Runs one YQArch test in a separate full-AutoCAD instance on a throw-away profile
# (YQTEST) whose support path points at a sandbox copy of YQArch, on a copied drawing.
# The live install (C:\yqarch), the user's profile and any open AutoCAD session are
# not touched. After the run, the default profile is restored and YQTEST is deleted.
# Core Console cannot be used: yqarch.vlx needs ActiveX ("bad argument type: VLA-OBJECT nil").
$ErrorActionPreference = "Stop"
$project = Split-Path -Parent $PSScriptRoot
$root = Join-Path $project "outputs\yqarch-test"
$profiles = "HKCU:\Software\Autodesk\AutoCAD\R25.0\ACAD-8101:409\Profiles"
$regProfiles = "HKCU\Software\Autodesk\AutoCAD\R25.0\ACAD-8101:409\Profiles"
New-Item -ItemType Directory -Force $root | Out-Null
if (-not (Test-Path "$root\YQArch")) { Copy-Item "C:\yqarch\YQArch" "$root\YQArch" -Recurse }
if (-not (Test-Path "$root\test-plan.dwg")) { throw "Put a disposable drawing at $root\test-plan.dwg" }

$userDefault = (Get-ItemProperty $profiles).'(default)'
if ($userDefault -eq "YQTEST") { throw "Default profile is YQTEST; restore it to the user's profile first" }
reg copy "$regProfiles\$userDefault" "$regProfiles\YQTEST" /s /f | Out-Null
$general = "$profiles\YQTEST\General"
Set-ItemProperty $general -Name ACAD -Value ((Get-ItemProperty $general).ACAD -replace [regex]::Escape("C:\yqarch\YQArch"), "$root\YQArch")
try {
    $lsp = $root.Replace('\', '/')
    Copy-Item "$root\test-plan.dwg" "$root\t-$Name.dwg" -Force
    $pre = "(setvar `"LOGFILEPATH`" `"$lsp/`")`r`n(setvar `"LOGFILEMODE`" 1)`r`n(setvar `"CMDECHO`" 1)`r`n(setq e0 (entlast))`r`nYQ_VER"  # CMDECHO: YQArch's startup sets it to 0; YQ_VER: warm-up, the first command after startup loses input
    $post = @"
(setq out (open "$lsp/r-$Name.txt" "w") e e0 n 0)
(while (setq e (entnext e)) (setq n (1+ n) d (entget e)) (write-line (strcat (cdr (assoc 0 d)) " | " (cdr (assoc 8 d))) out))
(write-line (strcat "NEW " (itoa n)) out)
(close out)
(setvar "LOGFILEMODE" 0)
_.QSAVE
_.QUIT _Y
"@
    ($pre + "`r`n" + $Body + "`r`n" + $post) | Set-Content "$root\s-$Name.scr" -Encoding ascii
    $acad = Join-Path $env:ProgramFiles "Autodesk\AutoCAD 2025\acad.exe"
    $p = Start-Process -FilePath $acad -ArgumentList @('/nologo', '/p', 'YQTEST', '/b', "`"$root\s-$Name.scr`"", "`"$root\t-$Name.dwg`"") -PassThru
    if (-not $p.WaitForExit($Timeout * 1000)) {
        Stop-Process -Id $p.Id -Force  # only the instance this script started
        "[$Name] TIMEOUT: the command is waiting for a dialog or live mouse input"
    } else { "[$Name] finished" }
    if (Test-Path "$root\r-$Name.txt") { Get-Content "$root\r-$Name.txt" | Group-Object | ForEach-Object { "  $($_.Count) x $($_.Name)" } }
    $log = Get-ChildItem $root -Filter "t-$Name*.log" | Sort-Object LastWriteTime | Select-Object -Last 1
    if ($log) { Get-Content $log.FullName | Where-Object { $_ -match '\S' -and $_ -notmatch '^Command: \(|^\(|^"|^#<|^nil$' } | Select-Object -Last 30 }
} finally {
    # acad.exe /p makes YQTEST the default profile: put the user's back, then delete YQTEST
    Set-ItemProperty $profiles -Name '(default)' -Value $userDefault
    reg delete "$regProfiles\YQTEST" /f | Out-Null
}
