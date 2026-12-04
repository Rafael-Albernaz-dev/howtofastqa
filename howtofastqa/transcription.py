"""Run offline transcription for one closed audio block."""

import argparse
import os
import wave
from pathlib import Path

from session import DATA, write_json


def read_pcm(path):
    import numpy as np

    with wave.open(str(path), "rb") as audio:
        if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (1, 2, 16000):
            raise ValueError("Formato esperado: WAV PCM mono, 16 bits, 16 kHz.")
        frames = audio.getnframes()
        pcm = audio.readframes(frames)
    if not frames or len(pcm) != frames * 2:
        raise ValueError("O bloco não possui áudio PCM completo.")
    return np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("audio", type=Path, nargs="?")
    parser.add_argument("output", type=Path, nargs="?")
    args = parser.parse_args()
    if not args.prepare:
        os.environ["HF_HUB_OFFLINE"] = "1"
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model

    model_dir = DATA / "whisper-model"
    if args.prepare:
        required = ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt")
        if not all((model_dir / file).is_file() for file in required):
            download_model("base", output_dir=str(model_dir))
        WhisperModel(str(model_dir), device="cpu", compute_type="int8", cpu_threads=2)
        return
    if not (args.audio and args.output):
        parser.error("Informe os caminhos do áudio e da transcrição.")
    model = WhisperModel(str(model_dir), device="cpu", compute_type="int8", cpu_threads=2)
    segments, _ = model.transcribe(
        read_pcm(args.audio), language="pt", beam_size=3, vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
    )
    write_json(args.output, [
        {"start": round(part.start, 3), "end": round(part.end, 3), "text": part.text.strip()}
        for part in segments if part.text.strip()
    ])


if __name__ == "__main__":
    main()
