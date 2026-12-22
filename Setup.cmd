@echo off
setlocal
cd /d "%~dp0"
py -3.12 -I -m venv .venv || goto failure
".venv\Scripts\python.exe" -I -m pip --isolated install --disable-pip-version-check -r requirements.txt || goto failure
".venv\Scripts\python.exe" -I -m pip check || goto failure
"%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /r:System.Windows.Forms.dll /out:DEDM.exe Launcher.cs || goto failure
echo Installation complete. Launch DEDM.exe in this folder.
pause
exit /b 0
:failure
echo Setup failed. Check Python 3.12 x64, .NET Framework, internet and write access.
pause
exit /b 1
