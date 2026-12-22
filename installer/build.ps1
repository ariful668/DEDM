$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $compiler = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
    $out = Join-Path $PSScriptRoot "build"
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    & $compiler /nologo /target:winexe /r:System.Windows.Forms.dll "/out:$out\DEDM.exe" Launcher.cs
    if ($LASTEXITCODE) { throw "Launcher compilation failed" }
    $files = @("DEDM.pyw","engine.py","manager.py","dedm_cli.py","bridge.py","direct.py","view.html","view.js","LICENSE","README.md",
        "extension/manifest.json","extension/overlay.js","extension/pair.html","extension/pair.js","extension/worker.js")
    $resources = foreach ($file in $files) { "/resource:$($file.Replace("/","\")),$file" }
    $exe = Join-Path $out "DEDM-2.0.0-beta.1-Setup-x64.exe"
    & $compiler /nologo /platform:x64 /target:exe /r:System.Windows.Forms.dll /r:Microsoft.CSharp.dll "/out:$exe" @resources "/resource:$out\DEDM.exe,DEDM.exe" "/resource:installer\windows.lock,windows.lock" installer\Setup.cs
    if ($LASTEXITCODE) { throw "Installer compilation failed" }
    Get-FileHash -LiteralPath $exe -Algorithm SHA256
} finally {
    Pop-Location
}

