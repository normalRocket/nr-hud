$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root
# 用 onedir：运行时不需要往 TEMP 解压，不会遇到 runtime-tmpdir 写死或
# "Could not create temporary directory!" 这类问题；发布时把 dist\NRHUD 整个压缩。
python -m PyInstaller --noconfirm --onedir --noconsole --name NRHUD `
  --distpath "$root\dist" --workpath "$root\build_tmp_onedir" --specpath "$root\build_tmp_onedir" `
  --collect-all grpc --collect-all google.protobuf --collect-all glfw --collect-all moderngl `
  --paths "$root" "$root\main.py"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Copy-Item "$root\README.md","$root\LICENSE","$root\config.example.json" "$root\dist\NRHUD\" -Force
Compress-Archive -Path "$root\dist\NRHUD" -DestinationPath "$root\dist\NRHUD-win64.zip" -Force
Write-Host "Built: $root\dist\NRHUD\NRHUD.exe"
Write-Host "Zip:   $root\dist\NRHUD-win64.zip"
