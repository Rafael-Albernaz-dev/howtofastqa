import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "howtofastqa"))
import report
import session


class ReportTests(unittest.TestCase):
    def test_transcription_failure_and_recovery_are_visible_after_reopening(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            qa = session.Session(root, "QA")
            session.write_json(root / "sessao.json", {"title": "QA"})
            qa.note("block_started", id=1, file="audio/bloco-001.wav")
            qa.note("block_stopped", id=1, status="ready", duration=5)
            qa.note("transcription_result", id=1, error="Modelo local indisponível.")

            qa = session.Session.load(root)
            failed = report.export(qa).read_text()
            self.assertIn("Falha na última tentativa de transcrição", failed)
            self.assertIn("Modelo local indisponível.", failed)
            self.assertNotIn("Transcrição pendente.", failed)

            qa.note("transcription_result", id=1)
            session.write_json(report.transcript_path(qa, qa.blocks[0]), [
                {"start": 0, "end": 5, "text": "PPPoE connected."}
            ])
            completed = report.export(session.Session.load(root)).read_text()
            self.assertIn("Transcrição concluída.", completed)
            self.assertNotIn("Modelo local indisponível.", completed)

    def test_timeline_orders_speech_and_print_without_overwriting_notes(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(session, "DATA", Path(directory)):
            active = session.Session.create("Portal do cliente")
            active.note("block_started", id=1, file="audio/bloco-001.wav")
            active.note("print_saved", id=1, offset=2.5, file="evidencias/001.png", monitor="DP-0")
            active.note("block_stopped", id=1, status="ready", duration=8)
            session.write_json(report.transcript_path(active, active.blocks[0]), [
                {"start": 4, "end": 6, "text": "Erro [observado]."},
                {"start": 0, "end": 2, "text": "Cliquei em continuar."},
            ])
            authored = active.root / "relatorio.md"
            authored.write_text("Revisado pela equipe.")
            exported = report.export(active).read_text()
            self.assertLess(exported.index("Cliquei"), exported.index("001.png"))
            self.assertLess(exported.index("001.png"), exported.index("Erro"))
            self.assertIn("(evidencias/001.png)", exported)
            self.assertIn(r"\[observado\]", exported)
            self.assertEqual(authored.read_text(), "Revisado pela equipe.")
