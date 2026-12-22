"""Command line for direct transfers and local audio/video conversion."""
import argparse
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from direct import fetch, safe_name
from engine import valid


def convert(source, target, start, duration, compact):
    from media_tools import binary_path
    if not source.is_file() or source.suffix.lower() not in {
            ".mp4", ".mov", ".webm", ".mkv", ".m4a", ".ogg", ".mp3", ".wav", ".flac"}:
        raise ValueError("Unsupported media")
    cmd = [str(binary_path()), "-nostdin", "-v", "error", "-xerror",
           "-n", "-protocol_whitelist", "file", "-format_whitelist",
           "mov,matroska,ogg,mp3,wav,flac", "-ss", str(start), "-i", str(source.resolve())]
    if duration is not None:
        cmd.extend(["-t", str(duration)])
    if target.suffix.lower() == ".mp3":
        cmd.extend(["-map", "0:a:0", "-c:a", "libmp3lame", "-b:a", "128k" if compact else "192k"])
    else:
        cmd.extend(["-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264",
                    "-crf", "28" if compact else "20", "-pix_fmt", "yuv420p",
                    "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:a", "aac",
                    "-movflags", "+faststart"])
    subprocess.run([*cmd, "-map_metadata", "-1", str(target)], check=True)
    if target.stat().st_size == 0:
        raise ValueError("Empty output")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    get = commands.add_parser("get", help="Read a direct URL from stdin")
    get.add_argument("--folder", type=Path, default=Path.cwd())
    get.add_argument("--connections", type=int, choices=range(1, 33), default=8)
    get.add_argument("--sha256", help="Reject files that do not match this digest")
    media = commands.add_parser("convert", help="Export a trusted local file to MP4 or MP3")
    media.add_argument("source", type=Path)
    media.add_argument("output", type=Path)
    media.add_argument("--start", type=float, default=0, help="Start offset in seconds")
    media.add_argument("--duration", type=float, help="Clip length in seconds")
    media.add_argument("--compact", action="store_true", help="Use lower quality for smaller output")
    args = parser.parse_args()
    if args.command == "get":
        if args.sha256 and not re.fullmatch("[a-fA-F0-9]{64}", args.sha256):
            parser.error("Expected a SHA-256 hex digest")
        url = sys.stdin.readline().strip()
        if not valid(url):
            parser.error("Provide an HTTP(S) URL on stdin")
        dest = args.folder / safe_name(url)
    else:
        if not math.isfinite(args.start) or args.start < 0 or (
                args.duration is not None and (not math.isfinite(args.duration) or args.duration <= 0)):
            parser.error("Invalid clip times")
        dest = args.output
        if dest.suffix.lower() not in {".mp3", ".mp4"}:
            parser.error("Choose an MP3 or MP4 output")
    if dest.exists():
        parser.error("Output already exists")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        staged = Path(tmp) / dest.name
        if args.command == "get":
            result = {}
            fetch(url, Path(tmp), None, result.update, args.connections)
            if args.sha256 and result["sha256"] != args.sha256.lower():
                parser.error("SHA-256 mismatch")
            print(result["sha256"])
        else:
            convert(args.source, staged, args.start, args.duration, args.compact)
        # Windows rename fails if another process created the destination.
        staged.rename(dest)
    print(dest)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError):
        sys.exit("Operation failed. Check input, permissions and output directory.")
