# 反复调用 render_3d.py，直到全部 4669 帧都有，崩溃的帧会在下一轮重试。
# 用法: powershell -File tools\render_loop.ps1
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$out = Join-Path $root "build\frames\3d"
for ($i = 1; $i -le 400; $i++) {
    $missing = 0
    for ($f = 0; $f -lt 4669; $f++) {
        if (-not (Test-Path (Join-Path $out ("{0:D5}.png" -f $f)))) { $missing++ }
    }
    "$(Get-Date -Format HH:mm:ss) pass $i missing $missing" | Out-File -Append (Join-Path $root "build\_bl\loop.log")
    if ($missing -eq 0) { "DONE" | Out-File -Append (Join-Path $root "build\_bl\loop.log"); break }
    & python -I tools/render_3d.py --scale 100 --samples 32 --out $out *> (Join-Path $root "build\_bl\loop_last.log")
    Start-Sleep -Seconds 2
}
