import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

try:
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("AyatanaAppIndicator3", "0.1")
    from gi.repository import Gtk
except (ImportError, ValueError) as error:
    raise unittest.SkipTest("GTK3 ou Ayatana AppIndicator indisponível") from error

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "howtofastqa"))
from app import App
from session import Session


class IndicatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not Gtk.init_check()[0]:
            raise unittest.SkipTest("Execute com xvfb-run para testar o indicador GTK")

    def test_menu_clicks_switch_categories_and_show_live_and_saved_time(self):
        with TemporaryDirectory() as root:
            app = App()
            menu = app.build_indicator_menu()
            self.addCleanup(menu.destroy)
            app.indicator = Mock()
            app.session = Session(Path(root), "Controle de QA")
            app.session.note("block_started", id=1, file="audio/bloco-001.wav")
            app.session.note("block_stopped", id=1, status="ready", duration=10)
            app.session.note("block_started", id=2, file="audio/bloco-002.wav")
            app.block, app.started, app.recorder = 2, 0, Mock()

            bug = app.finding_items["bug"][0]
            adjustment = app.finding_items["adjustment"][0]
            feature = app.finding_items["feature"][0]
            with patch.object(app, "recording_elapsed", return_value=2) as elapsed:
                app.set_status("Gravando")
                bug.activate()
                elapsed.return_value = 5
                app.update_recording_clock()
                self.assertEqual(app.total_item.get_label(), "Gravação total · 00:00:15")
                self.assertEqual(bug.get_label(), "Bug · 00:00:03")
                self.assertTrue(bug.get_active())
                app.indicator.set_label.assert_called_with("● REC 00:00:15 · Bug 00:00:03", "")

                adjustment.activate()
                self.assertFalse(bug.get_active())
                self.assertTrue(adjustment.get_active())
                elapsed.return_value = 7
                adjustment.activate()
                self.assertFalse(adjustment.get_active())
                self.assertEqual(adjustment.get_label(), "Ajuste · 00:00:02")

                feature.activate()
                elapsed.return_value = 11
                app.pause_recording()
                self.assertFalse(feature.get_active())
                self.assertFalse(feature.get_sensitive())
                self.assertEqual(feature.get_label(), "Feature · 00:00:04")
                app.indicator.set_label.assert_called_with("", "")

            self.assertEqual(
                [(finding["category"], finding["offset"], finding["end_offset"])
                 for finding in app.session.findings.values()],
                [("bug", 2, 5), ("adjustment", 5, 7), ("feature", 7, 11)],
            )
