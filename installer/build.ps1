$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $compiler = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
    $out = Join-Path $PSScriptRoot "build"
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    & $compiler /nologo /target:winexe /r:System.Windows.Forms.dll "/out:$out\DEDM.exe" Launcher.cs
    if ($LASTEXITCODE) { throw "Launcher compilation failed" }
    & py -3.12 -I installer/package.py
    if ($LASTEXITCODE) { throw "Packaging failed" }
    $exe = Join-Path $out "DEDM-2.0.0-beta.3-Setup-x64.exe"
    & $compiler /nologo /platform:x64 /target:winexe /r:System.Drawing.dll /r:System.Windows.Forms.dll /r:Microsoft.CSharp.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll "/out:$exe" "/resource:$out\application.zip,application.zip" installer\Setup.cs
    if ($LASTEXITCODE) { throw "Installer compilation failed" }
    Get-FileHash -LiteralPath $exe -Algorithm SHA256
} finally {
    Pop-Location
}

