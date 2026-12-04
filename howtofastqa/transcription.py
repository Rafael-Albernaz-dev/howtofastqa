"""Transcribe a closed WAV locally, using Qwen3-ASR and Silero VAD."""

import argparse
import json
import os
import signal
import subprocess
import sys
import wave
from pathlib import Path
from tempfile import TemporaryFile

from glossary import format_terms
from session import CONFIG, QWEN, read_json, write_json

RATE = 16000
STARTED = "input_audio_buffer.speech_started"
STOPPED = "input_audio_buffer.speech_stopped"
COMPLETED = "conversation.item.input_audio_transcription.completed"
FAILED = "conversation.item.input_audio_transcription.failed"


def parse_events(events, duration):
    starts = {}
    ends = {}
    segments = []
    try:
        for line in events:
            event = json.loads(line)
            kind = event["type"]
            if kind == FAILED:
                raise ValueError("O Qwen falhou ao transcrever um trecho do áudio.")
            if kind == STARTED:
                starts[event["item_id"]] = event["audio_start_ms"] / 1000
            elif kind == STOPPED:
                ends[event["item_id"]] = event["audio_end_ms"] / 1000
            elif kind == COMPLETED:
                item_id = event["item_id"]
                start = starts.pop(item_id)
                end = min(ends.pop(item_id), duration)
                text = event["transcript"].strip()
                if not 0 <= start < end:
                    raise ValueError("O Qwen retornou horários inválidos para um trecho.")
                if text:
                    segments.append({"start": start, "end": end, "text": text})
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError):
        raise ValueError("O Qwen retornou uma transcrição em formato inválido.") from None
    if starts or ends:
        raise ValueError("O Qwen não concluiu todos os trechos.")
    if not segments:
        raise ValueError("Nenhuma fala reconhecida. Confira o WAV e o microfone.")
    return sorted(segments, key=lambda segment: segment["start"])


def transcribe(path, output, vocabulary):
    speech = QWEN / "speech"
    model = QWEN / "qwen3-asr-0.6b-q5_k.gguf"
    vad = QWEN / "silero-vad.gguf"
    if not os.access(speech, os.X_OK) or not all(asset.is_file() for asset in (model, vad)):
        raise ValueError("Modelo local indisponível. Use install.py --prepare-model para preparar o Qwen.")

    command = [
        speech, "asr", model, "--device", "cpu", "--threads", "2",
        "--vad", vad, "--format", "json", "-",
    ]

    with wave.open(str(path), "rb") as audio, TemporaryFile() as events, TemporaryFile() as errors:
        if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (1, 2, RATE):
            raise ValueError("Formato esperado: WAV PCM mono, 16 bits, 16 kHz.")
        duration = audio.getnframes() / RATE
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=events, stderr=errors) as process:
            try:
                frames_left = audio.getnframes()
                while frames_left:
                    frames = min(RATE * 4, frames_left)
                    pcm = audio.readframes(frames)
                    if len(pcm) != frames * 2:
                        raise ValueError("O bloco não possui áudio PCM completo.")
                    process.stdin.write(pcm)
                    frames_left -= frames
                process.stdin.close()
                process.wait()
            except BrokenPipeError:
                process.wait()
            finally:
                if process.poll() is None:
                    process.kill()
            if process.returncode:
                errors.seek(0)
                details = errors.read().decode("utf-8", errors="replace").strip().splitlines()
                reason = next((line for line in reversed(details) if line.startswith("speech:")), "")
                raise ValueError(f"Falha no motor local Qwen (código {process.returncode}). {reason}".strip())
        events.seek(0)
        segments = parse_events(events, duration)
        for segment in segments:
            segment["text"] = format_terms(segment["text"], vocabulary)
        write_json(output, segments)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("audio", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    def cancel(*_):
        raise SystemExit(143)

    signal.signal(signal.SIGTERM, cancel)
    try:
        config = read_json(CONFIG) if CONFIG.is_file() else {}
        transcribe(args.audio, args.output, config.get("transcription_vocabulary", []))
    except (OSError, EOFError, wave.Error, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
