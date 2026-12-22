# DEDM - DE Download Manager

An open-source Windows download manager for files, video and audio. Queue links in batches, schedule transfers, resume supported downloads and send links from Chrome or Edge. Your queue stays on your computer.

## DEDM 2.0 Beta 3 for Windows

[Download standalone Windows x64 installer](https://github.com/ariful668/DEDM/releases/download/v2.0.0-beta.3/DEDM-2.0.0-beta.3-Setup-x64.exe) | [Release notes and SHA-256](https://github.com/ariful668/DEDM/releases/tag/v2.0.0-beta.3) | [Beta guide and source](https://github.com/ariful668/DEDM/tree/v2.0.0-beta.3)

Beta 3 adds a setup wizard, a video quality picker with estimated sizes, and optional browser download capture with file and domain exclusions. The unsigned preview includes Python. Install offline with .NET Framework 4.8 and WebView2 available. The first media operation downloads and verifies FFmpeg. Finish downloads and close previous versions before upgrading. Load the extension from the new installation and reload video tabs.

Choose eligible video sources in the browser popup, check supported public formats from the paired app, or convert and trim local files on the desktop. A tilde marks estimated sizes. Some sources do not provide enough data for an estimate.

## Previous preview (0.1.3)

[Download for Windows x64](https://github.com/ariful668/DEDM/releases/download/v0.1.3/DEDM-0.1.3-Setup-x64.exe) | [Release notes](https://github.com/ariful668/DEDM/releases/tag/v0.1.3) | [Installer details](installer/README.md) | [MIT license](LICENSE)

### Install 0.1.3 on Windows

Version 0.1.3 is an unsigned preview. You need Python 3.12 x64 with the Windows Python Launcher, Microsoft Edge WebView2 Runtime, .NET Framework 4.8 and internet access for dependencies.

1. Download the installer. Check its SHA-256 with PowerShell before running it.
2. Run the installer, then launch DEDM. To build from source instead, extract the source into a writable folder, run `Setup.cmd` and open `DEDM.exe`.
3. Select **New download**. Paste one URL per line. Choose **Direct file** for original files, **Best video** for supported media pages or **Audio only** for MP3. Review the destination and select **Add to queue**.

```powershell
Get-FileHash .\DEDM-0.1.3-Setup-x64.exe -Algorithm SHA256
```

Expected checksum for this installer only

```text
c67dc99d511bd46e02ba00f40ab4597b0a4c4b0caa42b4c3c407bb38002a4763
```

## Connect Chrome or Edge

1. Choose **Pair browser** and **Show extension folder**. Open `chrome://extensions` or `edge://extensions`, enable Developer mode and select **Load unpacked**. Choose the extension folder.
2. Enter the session code in the extension popup. Keep it private. Pair again after restarting either app.
3. Reload a video tab. Use the DEDM overlay or **Send current page**, then review the URL in the desktop app. Only accept trusted links. A page link may not resolve to a downloadable file.

The extension detects video elements on HTTP and HTTPS pages. Restrict site access in browser settings if needed. Pairing starts a receiver on `127.0.0.1:49683`. Keep this port local. The desktop app receives links you select and does not inherit your browser login.

**Download with Chrome login** lets the browser save a single eligible same-origin video using its current session without pairing. Check the browser's Downloads list for the result. Embedded players are excluded. **Show site download** highlights a site's own download control when available. For restricted players, use the provider's official offline options.

## Troubleshooting

- **Local receiver off** means browser pairing is inactive. You can still paste URLs manually.
- For failed jobs, open **Details**. HTTP 500 indicates a server error for that request. Check the source and retry later.
- Use only content you are authorized to download. An accessible player does not guarantee a downloadable file.

## Formats and limits

- Best video uses yt-dlp for supported video pages, MP4, HLS and DASH. Resolution caps need format metadata. Audio only exports MP3. EN/BN sidecar subtitles require available tracks. A playlist is limited to one video.
- Direct file handles original file URLs including PDF and ZIP. Up to four concurrent byte ranges are used when a strong ETag and range support are present. Changed validators stop assembly. Other hosts may restart from zero. Hover over the completed filename for SHA-256. Unsupported filename extensions gain a .download suffix. Treat downloaded files as untrusted.
- Preferences allows 1–4 concurrent jobs. Per-job throttling is approximate, especially with fragmented media. Pause is cooperative. Some processing must finish. Resume depends on server support and valid links. No automatic refresh of expired URLs.
- Keep the app running for schedules. Saved queue is opt-in under %LOCALAPPDATA%/DEDM/queue.json. URLs containing ? or # are excluded. Other URLs may contain secrets in paths. Keep saving off for sensitive links. File names and partial data remain on disk after removal. No secure storage or guaranteed redaction of downloaded filenames.
- Some sources require provider support, a separate runtime, login, geographic availability or official offline access. No DRM circumvention, password handling, paywall bypass, cookie capture or automated challenge solving. No universal site guarantee. Video support depends on upstream extractors.

## Local verification

Run from the project directory after setup.

    .venv\Scripts\python.exe -m unittest -v test_dedm
    node --test test_extension.cjs

Python tests use a temporary local HTTP server and synthetic audio/video. JS tests use a simulated browser environment and need a recent Node.js. For optional browser tests use a separate Python environment with imageio-ffmpeg and Playwright. Run python -m playwright install chromium, then python test_browser.py. The test uses a disposable Chromium profile and local fixture. Chrome pairing was tested on Windows. Edge and setup on a different PC remain unverified.

## License and provenance

MIT for DEDM source. The source archive excludes the Python environment, third-party binaries, downloaded files and user settings. Dependencies installed separately retain their own licenses, including yt-dlp, imageio-ffmpeg, the selected FFmpeg build, pywebview and WebView2. Review applicable licenses before redistributing binaries. AI-assisted implementation and tests. No claim of independent human audit.

