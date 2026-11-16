# Bring downloaded CAD block files into the owner's block library: copy any .dwg from -From into A:\AUTO CAD\blocks\library
# (never deleting or moving the originals), then list each file's blocks and export it to DXF R12 with AutoCAD Core Console,
# so cadlib.items() can read its drawings. The library stays on the owner's drive and is never committed.
param([string]$From = "")
if ($From) { New-Item -ItemType Directory -Force "A:\AUTO CAD\blocks\library" | Out-Null; foreach ($f in Get-ChildItem $From -Filter *.dwg) { $dst = Join-Path "A:\AUTO CAD\blocks\library" $f.Name; if (-not (Test-Path -LiteralPath $dst)) { Copy-Item -LiteralPath $f.FullName $dst } } }
$lib = "A:\AUTO CAD\blocks\library"; $out = "$lib\dxf"; $acc = "C:\Program Files\Autodesk\AutoCAD 2025\accoreconsole.exe"
$tmp = "$env:TEMP\archai-lib"; New-Item -ItemType Directory -Force $tmp | Out-Null
foreach ($f in Get-ChildItem $lib -Filter *.dwg) {
  $b = $f.BaseName; $dxf = "$out\$b.dxf"; $txt = "$out\$b.blocks.txt"
  if ((Test-Path $dxf) -and (Test-Path $txt)) { continue }
  $t = $txt.Replace([char]92, [char]47); $d = $dxf.Replace([char]92, [char]47)
  $scr = @"
(setq f (open "$t" "w"))
(write-line (strcat "units=" (itoa (getvar "INSUNITS"))) f)
(setq b (tblnext "BLOCK" T))
(while b (if (/= (substr (cdr (assoc 2 b)) 1 1) "*") (progn (setq n 0 e (cdr (assoc -2 b))) (while e (setq n (1+ n) e (entnext e))) (write-line (strcat "block|" (cdr (assoc 2 b)) "|" (itoa n)) f))) (setq b (tblnext "BLOCK")))
(setq ss (ssget "_X" '((0 . "INSERT") (410 . "Model"))) i 0)
(if ss (repeat (sslength ss) (setq ed (entget (ssname ss i)) i (1+ i)) (write-line (strcat "insert|" (cdr (assoc 2 ed)) "|" (rtos (car (cdr (assoc 10 ed))) 2 1) "|" (rtos (cadr (cdr (assoc 10 ed))) 2 1) "|" (rtos (cdr (assoc 41 ed)) 2 4)) f)))
(close f)
_.DXFOUT "$d" _V R12 16
_.QUIT _Y
"@
  $s = "$tmp\$b.scr"; Set-Content -LiteralPath $s -Value $scr -Encoding ASCII
  $p = Start-Process $acc -ArgumentList "/i `"$($f.FullName)`" /s `"$s`" /l en-US" -PassThru -WindowStyle Hidden
  if (-not $p.WaitForExit(180000)) { $p.Kill(); "TIMEOUT $b" }
}
"done: $((Get-ChildItem $out -Filter *.dxf).Count) dxf, $((Get-ChildItem $out -Filter *.blocks.txt).Count) lists"
