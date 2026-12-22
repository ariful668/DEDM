# Windows x64 standalone installer

Download the unsigned preview from [GitHub Releases](https://github.com/ariful668/DEDM/releases). Verify its SHA-256 against the release notes. Respect Windows security warnings.

The offline installer requires .NET Framework 4.8 and the app uses the Edge WebView2 Runtime. By default, setup extracts an isolated CPython runtime, pinned packages, the desktop app and the unpacked browser extension to `%LOCALAPPDATA%\Programs\DEDM\2.0.0-beta.3`. Select **Next**, accept the default folder or use **Browse** to choose a private local parent folder. Setup appends the versioned DEDM folder. Optionally request a desktop shortcut and select **Install**. After runtime verification, select **Finish** with or without launching the app. Setup always adds a per-user Start menu shortcut. No system Python, pip or administrator access is needed. The installer refuses to overwrite an existing version directory.

FFmpeg is optional for direct file transfers. On the first media job DEDM downloads the pinned Windows wheel from PyPI, verifies its SHA-256 and extracts the media tool into runtime/tools. Keep internet access available for this step. The FFmpeg executable is not redistributed in the installer. Third-party runtime licenses are included under runtime and runtime/packages.

To uninstall, close DEDM, remove the unpacked extension, then remove the version directory and its shortcuts. Keep any downloads and shared queue you want to preserve.

## Build and test

On a build machine with 64-bit Python 3.12, the Windows Python Launcher, pip, .NET Framework 4.8 and internet access, run `./installer/build.ps1`. It packages the pinned embeddable Python archive from python.org and dependencies from windows.lock. Run the resulting EXE with `--test` in a new directory to install there with a local shortcut. The test mode has no prompts and does not modify Start or the desktop, and never launches DEDM. Use the process exit code (0 for success, 1 for installation failure, 2 for invalid arguments or cancellation). From inside the resulting DEDM test install directory, run runtime/python.exe -I with the absolute path to installer/test_install.py to check isolated runtime paths, hidden WebView2 startup and the desktop bridge.
