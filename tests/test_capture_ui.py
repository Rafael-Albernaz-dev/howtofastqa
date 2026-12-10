import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "howtofastqa"))

try:
    import capture_ui
except (ImportError, ValueError) as error:
    raise unittest.SkipTest("GTK3 indisponível") from error


class RegionCaptureTest(unittest.TestCase):
    def capture(self, script):
        with TemporaryDirectory() as fixtures:
            program = Path(fixtures) / "gnome-screenshot"
            program.write_text(f"#!{sys.executable}\n{script}", encoding="utf-8")
            program.chmod(0o700)
            scratch = TemporaryDirectory(dir=fixtures)
            loop = capture_ui.GLib.MainLoop()
            results = []

            def finished(png, error):
                results.append((png, error))
                loop.quit()

            def timed_out():
                loop.quit()
                return capture_ui.GLib.SOURCE_REMOVE

            with (
                patch.object(capture_ui.GLib, "find_program_in_path", return_value=str(program)),
                patch.object(capture_ui, "TemporaryDirectory", return_value=scratch),
            ):
                capture_ui.capture_region(finished)
                timeout = capture_ui.GLib.timeout_add_seconds(5, timed_out)
                loop.run()
                if results:
                    capture_ui.GLib.source_remove(timeout)

            self.assertEqual(len(results), 1)
            self.assertFalse(Path(scratch.name).exists())
            return results[0]

    def test_native_region_is_read_before_removing_private_files(self):
        png, error = self.capture(
            "import os, sys\n"
            "from pathlib import Path\n"
            "assert sys.argv[1:3] == ['--area', '--file']\n"
            "assert len(sys.argv) == 4\n"
            "output = Path(sys.argv[3])\n"
            "assert output.parent == Path(os.environ['XDG_CACHE_HOME'])\n"
            "assert output.parent.stat().st_mode & 0o777 == 0o700\n"
            "assert os.environ['GSETTINGS_BACKEND'] == 'memory'\n"
            "output.write_bytes(b'captured PNG')\n"
        )
        self.assertEqual(png, b"captured PNG")
        self.assertIsNone(error)

    def test_cancel_does_not_supply_an_image(self):
        self.assertEqual(self.capture("pass\n"), (None, None))

    def test_failure_preserves_native_error(self):
        png, error = self.capture("import sys\nsys.exit('Seletor indisponível')\n")
        self.assertIsNone(png)
        self.assertIsInstance(error, ValueError)
        self.assertEqual(str(error), "Seletor indisponível")

    def test_missing_native_program_suggests_correct_package(self):
        with patch.object(capture_ui.GLib, "find_program_in_path", return_value=None):
            with self.assertRaisesRegex(ValueError, "pacote gnome-screenshot"):
                capture_ui.capture_region(self.fail)
