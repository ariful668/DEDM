import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from convert_ui import export_media
from manager import Manager
from media_tools import binary_path


class ExportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "sample.mp4"
        self.dest = self.root / "export.mp3"
        self.window = Mock()
        self.window.create_file_dialog.side_effect = [(str(self.source),), (str(self.dest),)]

    def test_conversion(self):
        subprocess.run([str(binary_path()), "-loglevel", "error", "-f", "lavfi", "-i",
                        "sine=duration=2", "-c:a", "aac", str(self.source)], check=True)
        before = self.source.read_bytes()
        self.assertEqual(export_media(self.window, "mp3", 0.5, 0.4, True), "Saved export.mp3")
        self.assertGreater(self.dest.stat().st_size, 100)
        self.assertEqual(before, self.source.read_bytes())

    def test_bad_input_and_cancel(self):
        for values in [("file.mp3", 0, None, False), ("mp3", -1, None, False),
                       ("mp4", 0, float("nan"), True), ("mp4", 0, 0, False)]:
            self.assertIn("Check", export_media(self.window, *values))
        self.window.create_file_dialog.assert_not_called()
        self.window.create_file_dialog.side_effect = [None]
        self.assertIn("cancelled", export_media(self.window, "mp4", 0, None, False))

    def test_racing_output(self):
        def race(source, stage, *args):
            self.dest.write_bytes(b"keep")
            stage.write_bytes(b"new")
        with patch("convert_ui.convert", race):
            self.assertIn("already exists", export_media(self.window, "mp3", 0, None, False))
        self.assertEqual(self.dest.read_bytes(), b"keep")

    def test_single_task(self):
        manager = Manager(self.root / "queue.json")
        manager._window = self.window
        args = ("mp3", 0, None, False)

        def busy(*_):
            self.assertIn("Wait", manager.export_media(*args))
            self.assertFalse(manager._closing())
            return "ok"
        with patch("convert_ui.export_media", busy):
            self.assertEqual(manager.export_media(*args), "ok")
        self.assertTrue(manager._closing())
