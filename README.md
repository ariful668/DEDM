# DEDM - DE Download Manager

**2.0 beta 3** includes its own Python runtime. The browser popup lists eligible video sources with individual sizes and supports explicit format lookup through a paired desktop app. Finish existing downloads before upgrading. Versions share a local queue.

An open-source Windows download manager for files, video and audio. Queue links in batches, schedule transfers, resume supported downloads and send links from Chrome or Edge. Your queue stays on your computer.

[Download for Windows x64](https://github.com/ariful668/DEDM/releases/download/v2.0.0-beta.3/DEDM-2.0.0-beta.3-Setup-x64.exe) | [Release notes](https://github.com/ariful668/DEDM/releases/tag/v2.0.0-beta.3) | [Installer details](installer/README.md) | [MIT license](LICENSE)

## Install on Windows

Finish active downloads and close previous versions before installing. The standalone x64 installer works offline with Microsoft Edge WebView2 Runtime and .NET Framework 4.8 installed. You do not need Python or pip. The first video job or conversion downloads FFmpeg from a pinned, SHA-256-verified imageio-ffmpeg wheel on PyPI. Direct files do not need this step.

1. Download the installer. Check its SHA-256 with PowerShell before running it.
2. Run the installer, then launch DEDM. For a source build, install Python 3.12 x64 with the Windows Python Launcher, then extract the source into a writable folder, run `Setup.cmd` and open `DEDM.exe`.
3. Select **New download**. Paste one URL per line. Choose **Direct file** for original files, **Best video** for supported media pages or **Audio only** for MP3. Review the destination and select **Add to queue**.

```powershell
Get-FileHash .\DEDM-2.0.0-beta.3-Setup-x64.exe -Algorithm SHA256
```

Compare the result with the SHA-256 in the release notes before installing.

## Connect Chrome or Edge

1. Choose **Pair browser** and **Show extension folder**. Open `chrome://extensions` or `edge://extensions`, enable Developer mode and select **Load unpacked**. Choose the extension folder.
2. Enter the session code in the extension popup. Keep it private. Pair again after restarting either app.
3. Reload a video tab. Use the DEDM overlay or **Send current page**, then review the URL in the desktop app. Only accept trusted links. A page link may not resolve to a downloadable file.

The extension detects video elements on HTTP and HTTPS pages. Restrict site access in browser settings if needed. Pairing starts a receiver on `127.0.0.1:49683`. Keep this port local. The desktop app receives links you select and does not inherit your browser login.

Open the extension popup on an eligible, visible same-origin video to see a local frame thumbnail, current pixel dimensions and file size. The popup can request same-origin HEAD metadata for eligible video sources. It does not follow redirects or transfer cookies to the desktop. If the browser cannot capture the frame or the server does not report a reliable size, that detail is omitted or shown as unknown. Eligible native video elements with same-origin source alternatives can list each supported file with its own quality label and size. A file label can come from the page. To limit network traffic, the popup checks the first eight source sizes on open and requests additional sizes when you select those sources. The popup never sends your login to the desktop. When updating, load the new extension folder and reload the video tab.

On a supported public YouTube watch page, click **DEDM · Quality**, select a format, then choose **Review in DEDM**. This uses the public page address without your login. The extension keeps native downloads disabled when the player requests it.

For a public YouTube watch page or Vimeo video, pair the extension, then select **Check formats**. This explicit action sends the canonical page address to DEDM. Results depend on upstream support. A tilde marks estimated sizes, including combined audio and video or estimates based on bitrate and duration. Some formats have no reliable size. Select a format and confirm it in the desktop app before downloading. Recheck after 10 minutes or after inspecting another video. No account cookies are transferred.

**Download with Chrome login** lets the browser save a single eligible same-origin video using its current session without pairing. Check the browser's Downloads list for the result. Embedded players are excluded. **Show site download** highlights a site's own download control when available. For restricted players, use the provider's official offline options.

## Troubleshooting

- **Local receiver off** means browser pairing is inactive. You can still paste URLs manually.
- For failed jobs, open **Details**. HTTP 500 indicates a server error for that request. Check the source and retry later.
- Use only content you are authorized to download. An accessible player does not guarantee a downloadable file.

## Formats and limits

- Best video uses yt-dlp for supported video pages, MP4, HLS and DASH. Resolution caps need format metadata. Audio only exports MP3. EN/BN sidecar subtitles require available tracks. A playlist is limited to one video.
- Direct file handles original file URLs including PDF and ZIP. Up to 32 concurrent byte ranges (default 8, configurable for new jobs in Preferences) are used when a strong ETag and range support are present. Changed validators stop assembly. Other hosts may restart from zero. Hover over the completed filename for SHA-256. Unsupported filename extensions gain a .download suffix. Treat downloaded files as untrusted.
- Preferences allows 1–4 concurrent jobs. Per-job throttling is approximate, especially with fragmented media. Pause is cooperative. Some processing must finish. Resume depends on server support and valid links. No automatic refresh of expired URLs.
- Keep the app running for schedules. Saved queue is opt-in under %LOCALAPPDATA%/DEDM/queue.json. URLs containing ? or # are excluded. Other URLs may contain secrets in paths. Keep saving off for sensitive links. File names and partial data remain on disk after removal. No secure storage or guaranteed redaction of downloaded filenames.
- Some sources require provider support, a separate runtime, login, geographic availability or official offline access. No DRM circumvention, password handling, paywall bypass, cookie capture or automated challenge solving. No universal site guarantee. Video support depends on upstream extractors.

## Browser handoff and appearance (Beta 3)

Use the extension's **Download image with DEDM** or **Download link with DEDM** context menu on public HTTP(S) resources. To review browser downloads, pair first, then enable **Ask DEDM about new file downloads** in the popup. Chrome will request the optional downloads permission. The toggle is session-only. Turn it off before using another download manager.

Use **Capture exclusions** to keep selected file types or domains in Chrome for this session.

Eligible in-progress transfers pause while you review the name, category and optional schedule. **Keep in Chrome** or closing the review resumes Chrome. **Start in DEDM** hands the original URL to the paired app and cancels Chrome's transfer after queue acceptance. For private links or requests that require a session, stay in Chrome. Small downloads can finish before capture. Incognito, dangerous downloads and non-web URLs are excluded. If the popup or extension is interrupted, check Chrome Downloads for paused transfers.

Use **Setup guide** in the sidebar to preview a preset, change theme and accent, adjust density, or enable completion notifications. Only Apply saves the choices.

## Convert or trim

Open **Convert or trim** to export trusted local media as MP4 or MP3. Set a start offset and an optional duration in seconds. Choose a new file name. The smaller-file preset trades quality for compression and cannot guarantee a particular output size.

## Command line

Run from the standalone installation directory in PowerShell. For a source checkout use the virtual environment instead. Provide a direct file URL on standard input. Use an existing destination folder. An optional `--sha256` followed by a trusted 64-digit hex digest rejects mismatches before the result is moved into place. CLI transfers use temporary storage and do not resume across commands.

```powershell
'https://example.org/file.zip' | .\runtime\python.exe dedm_cli.py get --folder "$HOME\Downloads" --connections 8
.\runtime\python.exe dedm_cli.py convert input.mp4 clip.mp4 --start 10 --duration 30 --compact
.\runtime\python.exe dedm_cli.py convert input.mp4 audio.mp3
```

Use trusted local media only. Compact mode trades quality for a lower target bitrate or higher CRF. Output size depends on the input. Existing files are refused.

## Transfer benchmark

On Windows, [the local fixture](benchmark_server.py) served identical 64 MiB synthetic payloads at 2 MiB/s per response with a strong ETag. Run `python benchmark_server.py` from source. Use a unique URL per trial such as `http://127.0.0.1:18764/dedm-lab-p1.zip`. The data is a repeated byte pattern, not a real archive. Stop the fixture after testing.

| Client | Payload transfer time in seconds | Median MiB/s |
| --- | --- | --- |
| Prism 1.4.2 desktop | 4.015 | 15.94 |
| DEDM 2.0 beta 1 direct engine | 4.000, 4.016, 4.016 | 15.94 |

Measured from first payload response start to last payload write across 16 ranges of 4 MiB each, excluding probes, UI, assembly and verification. All four files matched SHA-256 `281e519df3077b557c6b03f5da83c4e8d397219259615dd7c3308f89cae8f2a6`. One Prism run and three DEDM runs on loopback do not establish a performance advantage or predict internet speed.

## Local verification

Run from the project directory after setup. For the optional desktop layout test, run `python test_view.py` in the Playwright environment described below.

    .venv\Scripts\python.exe -m unittest -v test_dedm test_formats test_convert_ui
    node --test test_extension.cjs

Python tests use a temporary local HTTP server and synthetic audio/video. JS tests use a simulated browser environment and need a recent Node.js. For optional browser tests use a separate Python environment with imageio-ffmpeg and Playwright. Run python -m playwright install chromium, then python test_browser.py. The test uses a disposable Chromium profile and local fixture. Chrome pairing was tested on Windows. Edge and setup on a different PC remain unverified.

## License and provenance

MIT for DEDM source. The source archive excludes the Python environment, third-party binaries, downloaded files and user settings. Dependencies installed separately retain their own licenses, including yt-dlp, imageio-ffmpeg, the selected FFmpeg build, pywebview and WebView2. Review applicable licenses before redistributing binaries. AI-assisted implementation and tests. No claim of independent human audit.

