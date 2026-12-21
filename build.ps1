$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root
# 不要加 --runtime-tmpdir：绝对路径会被写死进 bootloader，换台电脑就报
# "failed to create runtime-tmpdir path"。默认解压到系统 TEMP 才是可移植的。
python -m PyInstaller --noconfirm --onefile --noconsole --name NRHUD `
  --distpath "$root\dist" --workpath "$root\build_tmp_nr" --specpath "$root\build_tmp_nr" `
  --collect-all grpc --collect-all google.protobuf --collect-all glfw --collect-all moderngl `
  --paths "$root" "$root\main.py"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "Built: $root\dist\NRHUD.exe"
