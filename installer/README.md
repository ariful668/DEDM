# DEDM Windows setup

Download the x64 installer from [GitHub Releases](https://github.com/ariful668/DEDM/releases). This preview is unsigned. Check the SHA-256 against the release notes. Respect Windows security warnings. You can also build from reviewed source.

Requires 64-bit Windows, .NET Framework 4.8, Python 3.12 x64 with the Windows Python Launcher, WebView2 Runtime and internet access. Run as a regular user. Setup installs to `%LOCALAPPDATA%\Programs\DEDM\2.0.0-beta.1`, creates a virtual environment and adds a Start menu shortcut. It downloads the pinned Python packages from PyPI. Build dependencies for source distributions may also be fetched by pip. There is no bundled browser, Python or FFmpeg redistribution in the installer.

Load the optional extension from the installed `extension` directory as described in the project README. Existing downloads and queue settings are separate. Existing installation directories are never overwritten.

To uninstall, close DEDM, remove its extension from the browser if installed, and remove the versioned install directory and Start menu shortcut. Keep your downloads. An interrupted setup can leave a partial directory. Move that directory aside before retrying.

## Build and test

Run `./installer/build.ps1` from PowerShell with the .NET Framework C# compiler installed. The installer is written to `installer/build`. Running the installer with `--test` in a fresh temporary directory performs the same installation with a local shortcut under `DEDM test install` and no user prompts. This mode still downloads dependencies.

