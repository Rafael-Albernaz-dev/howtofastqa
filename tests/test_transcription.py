import json
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "howtofastqa"))

import report
import transcription
from glossary import format_terms, parse_glossary
from session import Session


class TranscriptionTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.wav = self.root / "bloco-001.wav"
        self.output = self.root / "transcricoes/bloco-001.json"
        with wave.open(str(self.wav), "wb") as audio:
            audio.setparams((1, 2, transcription.RATE, 0, "NONE", "not compressed"))
            audio.writeframes(struct.pack("<h", 1600) * (8 * transcription.RATE))

    def setup_engine(self, events, return_code=0):
        binary = self.root / "speech"
        binary.write_text(
            "#!/usr/bin/python3\n"
            "import sys\n"
            "assert sys.argv[-1] == '-' and sys.argv[sys.argv.index('--threads') + 1] == '2'\n"
            "assert not any(arg.startswith('--prompt') for arg in sys.argv)\n"
            "assert len(sys.stdin.buffer.read()) == 256000\n"
            f"print({events!r})\n"
            f"sys.exit({return_code})\n"
        )
        binary.chmod(0o700)
        (self.root / "qwen3-asr-0.6b-q5_k.gguf").touch()
        (self.root / "silero-vad.gguf").touch()
        return patch.object(transcription, "QWEN", self.root)

    def test_qwen_timings_and_text_reach_markdown(self):
        events = [
            {"type": transcription.STARTED, "item_id": "first", "audio_start_ms": 1000},
            {"type": transcription.STOPPED, "item_id": "first", "audio_end_ms": 4200},
            {"type": transcription.STARTED, "item_id": "second", "audio_start_ms": 6000},
            {"type": transcription.STOPPED, "item_id": "second", "audio_end_ms": 8200},
            {"type": transcription.COMPLETED, "item_id": "second", "transcript": "The p p p o e session is connected."},
            {"type": transcription.COMPLETED, "item_id": "first", "transcript": "Abri device settings."},
        ]
        with self.setup_engine("\n".join(json.dumps(event) for event in events)):
            transcription.transcribe(self.wav, self.output, ["PPPoE", "Device Settings", "FastTrack", "VLAN"])

        segments = json.loads(self.output.read_text())
        self.assertEqual([part["start"] for part in segments], [1, 6])
        self.assertEqual(segments[-1]["end"], 8)
        qa = Session(self.root, "QA")
        qa.blocks = [{"id": 1, "file": "bloco-001.wav", "status": "ready"}]
        qa.prints = [{"id": 1, "file": "prints/001.png", "offset": 5}]
        markdown = report.export(qa).read_text()
        self.assertLess(markdown.index("Device Settings"), markdown.index("prints/001.png"))
        self.assertLess(markdown.index("prints/001.png"), markdown.index("PPPoE"))
        self.assertNotIn("FastTrack", markdown)
        self.assertNotIn("VLAN", markdown)

    def test_failure_preserves_previous_transcript(self):
        self.output.parent.mkdir()
        self.output.write_text("[]\n")
        with self.setup_engine("", return_code=3), self.assertRaisesRegex(ValueError, "Falha no motor local"):
            transcription.transcribe(self.wav, self.output, [])
        self.assertEqual(self.output.read_text(), "[]\n")

    def test_incomplete_stream_is_not_successful(self):
        event = {"type": transcription.STARTED, "item_id": "unfinished", "audio_start_ms": 200}
        with self.assertRaisesRegex(ValueError, "não concluiu todos os trechos"):
            transcription.parse_events([json.dumps(event)], 1)

    def test_progress_advances_when_speech_is_transcribed(self):
        events = [
            {"type": transcription.STARTED, "item_id": "first", "audio_start_ms": 0},
            {"type": transcription.STOPPED, "item_id": "first", "audio_end_ms": 3000},
            {"type": transcription.STARTED, "item_id": "second", "audio_start_ms": 3100},
            {"type": transcription.STOPPED, "item_id": "second", "audio_end_ms": 8000},
            {"type": transcription.COMPLETED, "item_id": "first", "transcript": "Primeiro trecho."},
            {"type": transcription.COMPLETED, "item_id": "second", "transcript": "Segundo trecho."},
        ]
        progress = []
        with self.setup_engine("\n".join(json.dumps(event) for event in events)):
            transcription.transcribe(self.wav, self.output, [], progress.append)
        self.assertEqual(progress, [37, 99])

    def test_finding_boundaries_are_passed_to_qwen_as_separate_pcm_ranges(self):
        events = [
            {"type": transcription.STARTED, "item_id": "item", "audio_start_ms": 0},
            {"type": transcription.STOPPED, "item_id": "item", "audio_end_ms": 4000},
            {"type": transcription.COMPLETED, "item_id": "item", "transcript": "Descrição."},
        ]
        with self.setup_engine("\n".join(json.dumps(event) for event in events)):
            binary = self.root / "speech"
            binary.write_text(binary.read_text().replace(
                "assert len(sys.stdin.buffer.read()) == 256000",
                "size = len(sys.stdin.buffer.read())\n"
                "assert size in (64000, 128000)\n"
                "if size == 64000: sys.exit(0)",
            ))
            transcription.transcribe(self.wav, self.output, [], findings=[(7, 2, 6)])

        self.assertEqual(json.loads(self.output.read_text()), [
            {"start": 2, "end": 6, "text": "Descrição.", "finding": 7},
        ])

    def test_semicolon_markdown_keeps_phrases_and_deduplicates(self):
        glossary = "# Glossário\n\n- `PPPoE`; **Device Settings**; VLAN\n1. pppoe\nC++; Wi-Fi\n"
        self.assertEqual(parse_glossary(glossary), ["PPPoE", "Device Settings", "VLAN", "C++", "Wi-Fi"])

    def test_glossary_does_not_cross_punctuation_or_change_numbers(self):
        text = "Ative o fast track, veja fast. Track primeiro. Use vlan 120, não vlan 12."
        self.assertEqual(
            format_terms(text, ["FastTrack", "VLAN 120", "PPPoE"]),
            "Ative o FastTrack, veja fast. Track primeiro. Use VLAN 120, não vlan 12.",
        )
