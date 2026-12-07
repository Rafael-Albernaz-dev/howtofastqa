import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "howtofastqa"))
import session


class SessionTests(unittest.TestCase):
    def test_reopen_replays_evidence_and_marks_unclosed_audio(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(session, "DATA", Path(directory)):
            active = session.Session.create("Portal do cliente")
            active.note("block_started", id=1, file="audio/bloco-001.wav")
            active.note("block_stopped", id=1, status="ready", duration=4.0)
            active.note("print_saved", id=1, offset=2.25, file="evidencias/001.png", monitor="DP-0")
            active.note("block_started", id=2, file="audio/bloco-002.wav")
            restored = session.Session.load(active.root)
        self.assertEqual(restored.title, "Portal do cliente")
        self.assertEqual([block["status"] for block in restored.blocks], ["ready", "incomplete"])
        self.assertEqual(restored.prints[0]["offset"], 2.25)

    def test_monitor_geometry_keeps_coordinates(self):
        detected = session.monitors(
            "Monitors: 2\n 0: +*DP-0 1920/597x1080/336+0+0 DP-0\n"
            " 1: +DVI-D-0 563/408x2304/255-563+0 DVI-D-0\n"
        )
        self.assertEqual(detected["DP-0"], ("1920x1080+0+0", True))
        self.assertEqual(detected["DVI-D-0"], ("563x2304-563+0", False))

    def test_displayport_uses_the_connector_even_when_dvi_is_primary(self):
        detected = session.monitors(
            "Monitors: 2\n 0: +*DVI-D-0 900/408x1440/255+0+0 DVI-D-0\n"
            " 1: +QA 1920/560x1080/300+900+360 DP-0\n"
        )
        self.assertEqual(session.displayport_monitor(detected), "DP-0")
        self.assertEqual(detected["DP-0"][0], "1920x1080+900+360")
        with self.assertRaisesRegex(ValueError, "Nenhum monitor DisplayPort"):
            session.displayport_monitor({"DVI-D-0": detected["DVI-D-0"]})
        with self.assertRaisesRegex(ValueError, "mais de um DisplayPort"):
            session.displayport_monitor({**detected, "DP-1": ("1920x1080+0+0", False)})
