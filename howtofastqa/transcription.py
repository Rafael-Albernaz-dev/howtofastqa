"""Transcribe a closed WAV locally, using Qwen3-ASR and Silero VAD."""

import argparse
import json
import os
import signal
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryFile

from glossary import format_terms
from session import CONFIG, QWEN, atomic_write, read_json, write_json

RATE = 16000
STARTED = "input_audio_buffer.speech_started"
STOPPED = "input_audio_buffer.speech_stopped"
COMPLETED = "conversation.item.input_audio_transcription.completed"
FAILED = "conversation.item.input_audio_transcription.failed"


def parse_events(events, duration, on_progress=None, *, allow_silence=False):
    starts = {}
    ends = {}
    segments = []
    progress = 0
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
                percent = min(99, int(end * 100 / duration))
                if on_progress and percent > progress:
                    progress = percent
                    on_progress(percent)
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError):
        raise ValueError("O Qwen retornou uma transcrição em formato inválido.") from None
    if starts or ends:
        raise ValueError("O Qwen não concluiu todos os trechos.")
    if not segments and not allow_silence:
        raise ValueError("Nenhuma fala reconhecida. Confira o WAV e o microfone.")
    return sorted(segments, key=lambda segment: segment["start"])


def read_events(stream, duration, on_progress, allow_silence):
    with stream:
        return parse_events(stream, duration, on_progress, allow_silence=allow_silence)


def transcribe_frames(audio, command, start, end, on_progress, allow_silence):
    duration = (end - start) / RATE
    audio.setpos(start)
    with TemporaryFile() as errors, ThreadPoolExecutor(max_workers=1) as reader, subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors,
    ) as process:
        try:
            events = reader.submit(read_events, process.stdout, duration, on_progress, allow_silence)
            frames_left = end - start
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
        return events.result()


def audio_ranges(total, findings):
    position = 0
    for finding, start, end in findings:
        first, last = round(start * RATE), min(total, round(end * RATE))
        if not position <= first <= last:
            raise ValueError("Os intervalos dos achados no áudio são inválidos.")
        if first == last:
            continue
        if position < first:
            yield position, first, None
        yield first, last, finding
        position = last
    if position < total:
        yield position, total, None


def transcribe(path, output, vocabulary, on_progress=None, *, findings=()):
    speech = QWEN / "speech"
    model = QWEN / "qwen3-asr-0.6b-q5_k.gguf"
    vad = QWEN / "silero-vad.gguf"
    if not os.access(speech, os.X_OK) or not all(asset.is_file() for asset in (model, vad)):
        raise ValueError("Modelo local indisponível. Use install.py --prepare-model para preparar o Qwen.")

    command = [
        speech, "asr", model, "--device", "cpu", "--threads", "2",
        "--vad", vad, "--format", "json", "-",
    ]

    segments = []
    with wave.open(str(path), "rb") as audio:
        if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (1, 2, RATE):
            raise ValueError("Formato esperado: WAV PCM mono, 16 bits, 16 kHz.")
        total = audio.getnframes()
        for start, end, finding in audio_ranges(total, findings):
            def range_progress(percent):
                on_progress(min(99, int((start * 100 + (end - start) * percent) / total)))

            parts = transcribe_frames(audio, command, start, end, range_progress if on_progress else None,
                                      allow_silence=bool(findings))
            for part in parts:
                part["start"] += start / RATE
                part["end"] += start / RATE
                part["text"] = format_terms(part["text"], vocabulary)
                if finding is not None:
                    part["finding"] = finding
            segments.extend(parts)
            if findings and on_progress:
                range_progress(100)
    if not segments:
        raise ValueError("Nenhuma fala reconhecida. Confira o WAV e o microfone.")
    write_json(output, segments)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("audio", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--progress-file", type=Path)
    parser.add_argument("--finding", nargs=3, action="append", metavar=("ID", "INÍCIO", "FIM"), default=[])
    args = parser.parse_args()

    def cancel(*_):
        raise SystemExit(143)

    signal.signal(signal.SIGTERM, cancel)
    try:
        config = read_json(CONFIG) if CONFIG.is_file() else {}

        def publish_progress(percent):
            atomic_write(args.progress_file, str(percent).encode("ascii"))

        findings = [(int(finding), float(start), float(end)) for finding, start, end in args.finding]
        transcribe(args.audio, args.output, config.get("transcription_vocabulary", []),
                   publish_progress if args.progress_file else None, findings=findings)
    except (OSError, EOFError, wave.Error, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
