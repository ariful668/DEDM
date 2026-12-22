"""Desktop guardrails for reviewed browser downloads and local settings."""
import tempfile
import unittest
from pathlib import Path
from manager import Manager


class Handoff(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.folder = Path(root.name)
        self.app = Manager(self.folder / "queue.json")
        self.app._dest = self.folder
        self.item = dict(url="https://example.org/demo.jpg", category="Images", name="demo.jpg", start=0)

    def test_scheduled(self):
        result = self.app._accept_file(dict(self.item, start=4102444800))
        self.assertEqual(result["added"], 1)
        job = next(iter(self.app._jobs.values()))
        self.assertEqual(job["stage"], "Scheduled")
        self.assertEqual(job["profile"], "Direct file")
        self.assertEqual(Path(job["folder"]).parent, self.folder / "Images")
        self.assertEqual(self.app._accept_file(self.item)["added"], 0)

    def test_untrusted_values(self):
        for override in [dict(url="file:///x"),dict(category="../bad"),dict(url="https://u:p@example.org"),
                         dict(start=-1),dict(start=float("nan")),dict(name="")]:
            self.assertIn("error", self.app._accept_file({**self.item,**override}))
        self.assertFalse(self.app._jobs)
        self.app._accept_file(dict(self.item,name="../../bad.exe"))
        filename = self.app.snapshot()["rows"][0]["name"]
        self.assertEqual(filename,Path(filename).name)
        self.assertTrue(filename.endswith(".download"))

    def test_appearance(self):
        data = dict(theme="system",accent="amber",preset="simple",compact=True,
                    sidebar=True,details=False,stats=False,reduced=True,sound=False,completion=True)
        self.assertTrue(self.app.save_appearance(data))
        self.assertFalse(self.app.save_appearance(dict(data,compact="1")))
        self.assertFalse(self.app.save_appearance(dict(data,theme="unknown")))
        self.assertEqual(Manager(self.folder / "queue.json").appearance(),data)
