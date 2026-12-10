"""Render a reproducible source document without overwriting authored QA notes."""

import re
from datetime import datetime, timedelta
from pathlib import Path

from qa import reviewed_text
from session import ENVIRONMENT_FIELDS, FINDING_CATEGORIES, atomic_write, read_json


def transcript_path(session, block):
    return session.root / "transcricoes" / f"bloco-{block['id']:03d}.json"


def timecode(offset):
    seconds = max(0, int(offset))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def duration_clock(seconds):
    hours, remainder = divmod(max(0, int(seconds)), 3600)
    return f"{hours:02d}:{timecode(remainder)}"


def plain(value):
    return re.sub(r"([\\`*_|\[\]<>])", r"\\\1", " ".join(value.split()))


def timestamp(value, offset=0):
    if not isinstance(value, str):
        return None
    try:
        start = datetime.fromisoformat(value)
        if start.utcoffset() is not None:
            return (start + timedelta(seconds=offset)).isoformat(sep=" ", timespec="seconds")
    except (ValueError, OverflowError):
        pass
    return None


def block_time(block, offset=0):
    accurate = timestamp(block.get("audio_started_at"), offset)
    if accurate:
        return accurate
    fallback = timestamp(block.get("at"), offset)
    return f"≈ {fallback}" if fallback else None


def evidence_link(file):
    return f"[{Path(file).name}]({file})"


def event_time(session, event):
    block = next((item for item in session.blocks if item["id"] == event.get("block")), None)
    if block and "offset" in event:
        offset = event["offset"]
        absolute = block_time(block, offset)
        relative = f"bloco {block['id']:03d} · {timecode(offset)}"
        return f"{relative} · {absolute}" if absolute else relative
    return timestamp(event.get("at")) or ""


def render_findings(session, finding_audio, finding_speech):
    sections = {**FINDING_CATEGORIES, None: "Sem categoria"}
    groups = {category: [] for category in sections}
    for finding in session.findings.values():
        category = finding.get("category")
        groups[category if category in FINDING_CATEGORIES else None].append(finding)
    durations = session.finding_durations()
    lines = ["## Achados", ""]
    for category, findings in groups.items():
        if not findings:
            continue
        lines.extend((f"### {sections[category]}", ""))
        if category is not None:
            lines.extend((f"**Tempo acumulado** `{duration_clock(durations[category])}`", ""))
        for finding in findings:
            step = next((step for step in session.steps if step["id"] == finding.get("step")), None)
            step_label = f" · passo {step['number']}" if step else ""
            lines.append(f"- **Achado {finding['id']:03d}** {event_time(session, finding)}{step_label}")
            audio = finding_audio.get(finding["id"])
            if audio:
                link, end = audio
                lines.append(f"  - **Áudio** [`{timecode(finding['offset'])}` a `{timecode(end)}`]({link})")
            for offset, text in finding_speech.get(finding["id"], ()):
                lines.append(f"  - `{timecode(offset)}` **Fala** {text}")
            for field, label in (("expected", "Esperado"), ("observed", "Observado")):
                lines.append(f"  - **{label}** {plain(finding.get(field) or 'A completar')}")
            if finding.get("print_file"):
                lines.append(f"  - **Evidência** {evidence_link(finding['print_file'])}")
        lines.append("")
    return lines


def render(session, *, include_path=False):
    lines = [f"# HowToFastQA • {plain(session.title)}", ""]
    if include_path:
        origin = str(session.root.resolve()).replace("`", "\\`")
        lines.extend((f"**Pasta da sessão** `{origin}`", ""))
    created = timestamp(session.metadata.get("created_at"))
    if created:
        lines.extend((f"**Sessão criada em** {created}", ""))
    if session.blocks:
        lines.extend((f"**Tempo total de gravação** `{duration_clock(session.recording_duration())}`", ""))
    environment = session.metadata.get("environment", {})
    fields = [
        f"- **{label}** {plain(environment[key])}"
        for key, label in ENVIRONMENT_FIELDS.items() if environment.get(key)
    ]
    if fields:
        lines.extend(("## Ambiente da sessão", "", *fields, ""))
    lines.extend((
        "Registro de campo. Revise a transcrição, os horários aproximados e os prints antes de concluir o QA.", "",
        "Para cada cenário, preencha passos, esperado, observado, status e evidências.", "",
    ))
    if session.steps:
        lines.extend(("## Roteiro de homologação", ""))
        for step in session.steps:
            step_id = step["id"]
            result = session.step_results.get(step_id, {})
            when = event_time(session, result)
            detail = f" · {when}" if when else ""
            lines.append(f"- **Passo {step['number']} · {result.get('status', 'PENDENTE')}** {plain(step['text'])}{detail}")
            files = [
                evidence_link(item["file"]) for item in session.prints
                if session.print_steps.get(item["file"], item.get("step")) == step_id
            ]
            if files:
                lines.append(f"  - Prints {', '.join(files)}")
        lines.append("")
    finding_speech = {}
    finding_audio = {}
    for block in session.blocks:
        for finding, start, end in session.finding_ranges(block):
            link = f"{block['file']}#t={start:g},{end:g}"
            finding_audio[finding] = (link, end)
        transcript = transcript_path(session, block)
        timeline = []
        lines.extend((
            f"## Bloco {block['id']:03d}", "",
            f"Áudio [{Path(block['file']).name}]({block['file']})", "",
        ))
        started = block_time(block)
        if started:
            lines.extend((f"**Início do áudio** {started}", ""))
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
            for part in segments:
                text = plain(reviewed_text(part, session.corrections.get(block["id"], {})))
                finding = part.get("finding")
                if finding in finding_audio:
                    finding_speech.setdefault(finding, []).append((part["start"], text))
                else:
                    timeline.append((part["start"], f"**Fala** {text}"))
        elif block["status"] == "ready" and not error:
            lines.extend(("Transcrição pendente.", ""))
        for evidence in session.prints:
            if evidence["id"] == block["id"]:
                mode = {"region": " · região", "window": " · janela"}.get(evidence.get("mode"), "")
                timeline.append((evidence["offset"], f"**Print{mode}** {evidence_link(evidence['file'])}"))
        for offset, text in sorted(timeline):
            absolute = block_time(block, offset)
            detail = f" · {absolute}" if absolute else ""
            lines.append(f"- `{timecode(offset)}`{detail} {text}")
        lines.append("")
    if session.findings:
        lines.extend(render_findings(session, finding_audio, finding_speech))
    if session.errors:
        lines.extend(("## Ocorrências da coleta", "", *[f"- {plain(error)}" for error in session.errors], ""))
    return "\n".join(lines) + "\n"


def export(session):
    destination = session.root / "evidencias.md"
    atomic_write(destination, render(session).encode())
    return destination
