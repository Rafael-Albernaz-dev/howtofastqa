import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "howtofastqa"))

import qa
import report
from session import Session, write_json


class QAWorkflowTest(unittest.TestCase):
    def test_session_reload_and_portable_report_with_review(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            session = Session(root, "QA")
            session.save_metadata(created_at="2026-12-04T22:00:00-03:00",
                                  environment={"component": "Atlas [demo]", "tunnel": "Não informado"},
                                  steps=[{"id": "step", "number": 1, "text": "Validar convite"}])
            session.note("block_started", id=1, file="audio/001.wav")
            session.note("block_audio_ready", id=1, started_at="2026-12-04T23:59:58-03:00")
            session.note("step_selected", step="step")
            session.note("step_result", step="step", status="FALHOU", block=1, offset=3.2)
            session.note("print_saved", id=1, file="evidencias/001.png", offset=3.1, step="step", mode="region")
            session.note("finding_marked", id=1, block=1, offset=3.2, step="step")
            session.note("finding_reviewed", id=1, expected="Convite aceito", observed="Convite expirado",
                         print_file="evidencias/001.png")
            session.note("block_stopped", id=1, status="ready", duration=5)
            text = "Abri o internet. A internet funciona."
            output = report.transcript_path(session, session.blocks[0])
            write_json(output, [{"start": 0.5, "end": 3.0, "text": text}])
            start, end, replacement = next(qa.suggestions(text, {"internet": "InfraNet"}))
            session.note("transcript_correction", id=1, segment_start=0.5, segment_end=3.0,
                         text=text, start=start, end=end, replacement=replacement)
            reopened = Session.load(root)
            exported = report.export(reopened).read_text()
            copied = report.render(reopened, include_path=True)
            self.assertIn("Atlas \\[demo\\]", copied)
            self.assertIn("2026-12-05 00:00:01-03:00", copied)
            self.assertIn("Passo 1 · FALHOU", exported)
            self.assertIn("[001.png](evidencias/001.png)", exported)
            self.assertIn("**Observado** Convite expirado", exported)
            self.assertIn("Abri o InfraNet. A internet funciona.", exported)
            self.assertIn(text, output.read_text())
            self.assertIn(str(root.resolve()), copied)
            self.assertNotIn(str(root.resolve()), exported)

    def test_legacy_times_are_marked_as_approximate(self):
        self.assertEqual(report.block_time({"at": "2026-12-01T20:01:10-03:00"}, 2),
                         "≈ 2026-12-01 20:01:12-03:00")
        self.assertIsNone(report.block_time({"at": "inválido"}))

    def test_finding_intervals_and_speech_survive_reopening(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            session = Session(root, "QA")
            session.save_metadata()
            session.note("block_started", id=1, file="audio/001.wav")
            session.note("finding_marked", id=1, block=1, offset=1, describing=True)
            session.note("finding_ended", id=1, offset=3)
            session.note("finding_marked", id=2, block=1, offset=4, describing=True)
            session.note("block_stopped", id=1, status="ready", duration=7.5)
            write_json(report.transcript_path(session, session.blocks[0]), [
                {"start": 0.0, "end": 1.0, "text": "Narração inicial"},
                {"start": 1.0, "end": 3.0, "text": "Primeira descrição", "finding": 1},
                {"start": 3.0, "end": 4.0, "text": "Narração retomada"},
                {"start": 4.0, "end": 7.5, "text": "Segunda descrição", "finding": 2},
            ])
            reopened = Session.load(root)
            self.assertEqual(list(reopened.finding_ranges(reopened.blocks[0])), [(1, 1, 3), (2, 4, 7.5)])
            timeline, findings = report.render(reopened).split("## Achados")
            self.assertIn("Narração retomada", timeline)
            self.assertNotIn("Primeira descrição", timeline)
            self.assertIn("Primeira descrição", findings)
            self.assertIn("Segunda descrição", findings)
            self.assertIn("audio/001.wav#t=4,7.5", findings)

    def test_category_timers_and_markdown_span_recording_blocks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            session = Session(root, "QA")
            session.save_metadata()
            session.note("block_started", id=1, file="audio/001.wav")
            for number, category, start, end in (
                (1, "bug", 1, 3), (2, "adjustment", 3, 6), (3, "bug", 6, 9),
            ):
                session.note("finding_marked", id=number, block=1, offset=start, describing=True, category=category)
                session.note("finding_ended", id=number, offset=end)
            session.note("finding_marked", id=4, block=1, offset=9, describing=True)
            session.note("block_stopped", id=1, status="ready", duration=10)
            session.note("block_started", id=2, file="audio/002.wav")
            session.note("finding_marked", id=5, block=2, offset=2, describing=True, category="feature")

            self.assertEqual(session.recording_duration(live_block=2, live_duration=6), 16)
            self.assertEqual(session.finding_durations(live_block=2, live_duration=6),
                             {"bug": 5, "adjustment": 3, "feature": 4})

            session.note("finding_ended", id=5, offset=6)
            session.note("block_stopped", id=2, status="ready", duration=5)
            write_json(report.transcript_path(session, session.blocks[1]), [
                {"start": 2, "end": 5, "text": "Minha sugestão", "finding": 5},
            ])
            reopened = Session.load(root)
            self.assertEqual(reopened.recording_duration(), 15)
            self.assertEqual(reopened.finding_durations(), {"bug": 5, "adjustment": 3, "feature": 3})

            overview, bugs, adjustments, features, legacy = report.render(reopened).split("\n### ")
            self.assertIn("**Tempo total de gravação** `00:00:15`", overview)
            self.assertTrue(bugs.startswith("Bug\n"))
            self.assertIn("**Tempo acumulado** `00:00:05`", bugs)
            self.assertIn("Achado 001", bugs)
            self.assertIn("Achado 003", bugs)
            self.assertTrue(adjustments.startswith("Ajuste\n"))
            self.assertIn("Achado 002", adjustments)
            self.assertTrue(features.startswith("Feature\n"))
            self.assertIn("audio/002.wav#t=2,5", features)
            self.assertIn("Minha sugestão", features)
            self.assertTrue(legacy.startswith("Sem categoria\n"))
            self.assertIn("Achado 004", legacy)

    def test_import_ignores_other_sections_and_keeps_nested_text(self):
        markdown = (
            "# Produto\n1. Fora\n## Homologação do usuário\n"
            "1. Abrir o painel\n   detalhe do painel\n   1. Subpasso\n"
            "```text\n1. Dentro do exemplo\n```\n2) Validar o convite\n## Depois\n3. Fora\n"
        )
        self.assertEqual(qa.checklist(markdown), [
            {"number": 1, "text": "Abrir o painel detalhe do painel 1. Subpasso"},
            {"number": 2, "text": "Validar o convite"},
        ])
        self.assertEqual(qa.checklist("# Outra seção\n1. Fora"), [])
