"""Render a reproducible source document without overwriting authored QA notes."""

import re
from pathlib import Path

from session import atomic_write, read_json


def transcript_path(session, block):
    return session.root / "transcricoes" / f"bloco-{block['id']:03d}.json"


def timecode(offset):
    seconds = max(0, int(offset))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def plain(value):
    return re.sub(r"([\\`*_|\[\]<>])", r"\\\1", " ".join(value.split()))


def export(session):
    lines = [
        f"# HowToFastQA • {plain(session.title)}", "",
        "Registro de campo. Revise a transcrição, os horários aproximados e os prints antes de concluir o QA.", "",
        "Para cada cenário, preencha passos, esperado, observado, status e evidências.", "",
    ]
    for block in session.blocks:
        transcript = transcript_path(session, block)
        timeline = []
        lines.extend((
            f"## Bloco {block['id']:03d}", "",
            f"Áudio [{Path(block['file']).name}]({block['file']})", "",
        ))
        if block["status"] != "ready":
            lines.extend(("Gravação incompleta.", ""))
        error = block.get("transcription_error")
        if error:
            lines.extend((f"Falha na última tentativa de transcrição. {plain(error)}", ""))
        if transcript.exists():
            segments = read_json(transcript)
            if not segments:
                lines.extend(("Nenhuma fala reconhecida.", ""))
            elif not error:
                lines.extend(("Transcrição concluída.", ""))
            timeline.extend(
                (part["start"], f"**Fala** {plain(part['text'])}")
                for part in segments
            )
        elif block["status"] == "ready" and not error:
            lines.extend(("Transcrição pendente.", ""))
        for evidence in session.prints:
            if evidence["id"] == block["id"]:
                file = evidence["file"]
                timeline.append((evidence["offset"], f"**Print** [{Path(file).name}]({file})"))
        lines.extend(f"- `{timecode(offset)}` {text}" for offset, text in sorted(timeline))
        lines.append("")
    if session.errors:
        lines.extend(("## Ocorrências da coleta", "", *[f"- {plain(error)}" for error in session.errors], ""))
    destination = session.root / "evidencias.md"
    atomic_write(destination, ("\n".join(lines) + "\n").encode())
    return destination
