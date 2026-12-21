$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root
# 用 onedir：运行时不需要往 TEMP 解压，不会遇到 runtime-tmpdir 写死或
# "Could not create temporary directory!" 这类问题；发布时把 dist\NRHUD 整个压缩。
$add = @()
$font = "$root\hud\assets\font.otf"
if (Test-Path $font) { $add = @('--add-data', "$font;hud\assets") }
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
& $py -m PyInstaller --noconfirm --onedir --noconsole --name NRHUD `
  --distpath "$root\dist" --workpath "$root\build_tmp_onedir" --specpath "$root\build_tmp_onedir" `
  --collect-all grpc --collect-all google.protobuf --collect-all glfw --collect-all moderngl `
  @add --paths "$root" "$root\main.py"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Copy-Item "$root\README.md","$root\LICENSE","$root\config.example.json" "$root\dist\NRHUD\" -Force
Compress-Archive -Path "$root\dist\NRHUD" -DestinationPath "$root\dist\NRHUD-win64.zip" -Force

# 单文件发布：小启动器内嵌上面的 zip，首次运行解到 %LOCALAPPDATA%\NRHUD\app-<版本>
$csc = Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (Test-Path $csc) {
  & $csc /nologo /target:winexe /optimize+ /out:"$root\dist\NRHUD.exe" `
    /resource:"$root\dist\NRHUD-win64.zip",NRHUD.payload.zip `
    /reference:System.Windows.Forms.dll /reference:System.IO.Compression.dll `
    /reference:System.IO.Compression.FileSystem.dll "$root\packaging\launcher.cs"
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  Write-Host "Single exe: $root\dist\NRHUD.exe"
} else {
  Write-Warning "csc.exe not found; skipped single-file launcher"
}
Write-Host "Folder: $root\dist\NRHUD\NRHUD.exe"
Write-Host "Zip:    $root\dist\NRHUD-win64.zip"
