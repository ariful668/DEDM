"""Native, user-selected media export. No paths are accepted from WebView."""
import math
import os
from pathlib import Path
import subprocess
import tempfile

from dedm_cli import convert


def _seconds(value):
    return type(value) in (int, float) and 0 <= value <= 10**8 and math.isfinite(value)


def export_media(window, kind, start, duration, compact):
    if (kind not in ("mp4", "mp3") or type(compact) is not bool or not _seconds(start)
            or (duration is not None and (not _seconds(duration) or not duration))):
        return "Check format, start time and clip length."
    from webview import FileDialog
    try:
        files = window.create_file_dialog(
            FileDialog.OPEN, allow_multiple=False,
            file_types=("Media (*.mp4;*.mov;*.webm;*.mkv;*.m4a;*.ogg;*.mp3;*.wav;*.flac)",))
        if not files:
            return "Export cancelled."
        source = Path(files[0])
        selected = window.create_file_dialog(
            FileDialog.SAVE, directory=str(source.parent),
            save_filename=f"{source.stem}-export.{kind}",
            file_types=(f"{kind.upper()} (*.{kind})",))
        if not selected:
            return "Export cancelled."
        dest = Path(selected[0])
        if dest.suffix.lower() != "." + kind or ":" in dest.name:
            return f"Choose a new .{kind} file."
        if dest.exists():
            return "File already exists. Choose a new name."
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            staged = Path(tmp) / ("media." + kind)
            convert(source, staged, start, duration, compact)
            # Publish without replacing a file created while encoding.
            if os.name == "nt":
                staged.rename(dest)
            else:
                os.link(staged, dest)
        return "Saved " + dest.name
    except FileExistsError:
        return "File already exists. Choose a new name."
    except (OSError, ValueError, subprocess.CalledProcessError):
        return "Export failed. Check the input tracks, clip times, media helper and output folder."
