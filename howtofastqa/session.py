"""On-disk session format and capture metadata."""

import json
import os
import re
import tempfile
from datetime import datetime
from pathlib import Path
from uuid import uuid4


def xdg_path(variable, fallback):
    value = Path(os.environ.get(variable) or Path.home() / fallback)
    return value if value.is_absolute() else Path.home() / fallback


DATA = xdg_path("XDG_DATA_HOME", ".local/share") / "howtofastqa"
CONFIG = xdg_path("XDG_CONFIG_HOME", ".config") / "howtofastqa" / "config.json"
QWEN = DATA / "qwen-asr"
ENVIRONMENT_FIELDS = {
    "product": "Produto e versão",
    "component": "Componente e commit",
    "environment": "Ambiente",
    "machine": "Máquina ou papel",
    "account": "Conta ou papel de teste",
    "tunnel": "Túnel",
}
FINDING_CATEGORIES = {"bug": "Bug", "adjustment": "Ajuste", "feature": "Feature"}


def atomic_write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(content)
            handle.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def write_json(path, data):
    atomic_write(path, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode())


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def now():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def monitors(output):
    pattern = re.compile(
        r"^\s*\d+:[ \t]+([+*]*)(\S+)[ \t]+(\d+)/\d+x(\d+)/\d+([+-]\d+)([+-]\d+)([^\n]*)",
        re.MULTILINE,
    )
    return {
        connector: (f"{width}x{height}{x}{y}", "*" in flags)
        for flags, name, width, height, x, y, outputs in pattern.findall(output)
        for connector in (outputs.split() or [name])
    }


def displayport_monitor(options):
    candidates = [name for name in options if re.fullmatch(r"(?:DP|DisplayPort)-\d+(?:-\d+)*", name, re.I)]
    if len(candidates) == 1:
        return candidates[0]
    primary = [name for name in candidates if options[name][1]]
    if len(primary) == 1:
        return primary[0]
    if candidates:
        raise ValueError("Há mais de um DisplayPort ativo. Defina o monitor de QA como principal no GNOME.")
    raise ValueError("Nenhum monitor DisplayPort ativo. Conecte ou habilite o monitor para tirar o print.")


def finding_range(finding, duration):
    if not finding.get("describing"):
        return None
    start = min(finding["offset"], duration)
    end = min(finding.get("end_offset", duration), duration)
    return (start, end) if start < end else None


class Session:
    def __init__(self, root, title, metadata=None):
        self.root = root
        self.title = title
        self.metadata = dict(metadata or {})
        self.blocks = []
        self.prints = []
        self.errors = []
        self.active_step = None
        self.step_results = {}
        self.print_steps = {}
        self.findings = {}
        self.corrections = {}

    @property
    def steps(self):
        return self.metadata.get("steps", [])

    def finding_ranges(self, block):
        duration = block.get("duration", 0)
        for finding in self.findings.values():
            if finding.get("block") == block["id"]:
                interval = finding_range(finding, duration)
                if interval is not None:
                    yield finding["id"], *interval

    def recording_duration(self, live_block=None, live_duration=0):
        return sum(
            live_duration if block["id"] == live_block else block.get("duration", 0)
            for block in self.blocks
        )

    def finding_durations(self, live_block=None, live_duration=0):
        durations = {block["id"]: block.get("duration", 0) for block in self.blocks}
        if live_block is not None:
            durations[live_block] = live_duration
        totals = dict.fromkeys(FINDING_CATEGORIES, 0)
        for finding in self.findings.values():
            category = finding.get("category")
            if category in totals:
                interval = finding_range(finding, durations.get(finding.get("block"), 0))
                if interval is not None:
                    start, end = interval
                    totals[category] += end - start
        return totals

    def save_metadata(self, **changes):
        metadata = {"version": 1, "title": self.title, **self.metadata, **changes}
        write_json(self.root / "sessao.json", metadata)
        self.metadata = metadata

    @classmethod
    def create(cls, title, environment=None):
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        root = DATA / "sessions" / f"{stamp}-{uuid4().hex[:6]}"
        root.mkdir(parents=True, mode=0o700)
        session = cls(root, title)
        session.save_metadata(created_at=now(), environment=dict(environment or {}))
        return session

    @classmethod
    def load(cls, root):
        metadata = read_json(root / "sessao.json")
        session = cls(root, metadata["title"], metadata)
        log = root / "eventos.jsonl"
        if not log.is_file():
            return session
        for number, line in enumerate(log.read_text(encoding="utf-8").splitlines(), 1):
            try:
                session._apply(json.loads(line))
            except json.JSONDecodeError:
                session.errors.append(f"Evento ilegível na linha {number}.")
        return session

    def note(self, kind, **details):
        event = {"kind": kind, "at": now(), **details}
        with (self.root / "eventos.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(event, ensure_ascii=False) + "\n")
        self._apply(event)

    def _apply(self, event):
        kind = event["kind"]
        if kind == "block_started":
            self.blocks.append({**event, "status": "incomplete"})
        elif kind == "block_audio_ready":
            block = next(block for block in self.blocks if block["id"] == event["id"])
            block["audio_started_at"] = event["started_at"]
        elif kind == "block_stopped":
            block = next(block for block in self.blocks if block["id"] == event["id"])
            block.update(status=event["status"], duration=event["duration"])
        elif kind == "transcription_result":
            block = next(block for block in self.blocks if block["id"] == event["id"])
            block["transcription_error"] = event.get("error")
        elif kind == "print_saved":
            self.prints.append(event)
        elif kind == "step_selected":
            self.active_step = event["step"]
        elif kind == "step_result":
            self.step_results[event["step"]] = event
        elif kind == "print_step":
            self.print_steps[event["file"]] = event["step"]
        elif kind == "finding_marked":
            self.findings[event["id"]] = dict(event)
        elif kind == "finding_ended":
            self.findings[event["id"]]["end_offset"] = event["offset"]
        elif kind == "finding_reviewed":
            self.findings[event["id"]].update(
                expected=event["expected"], observed=event["observed"], print_file=event["print_file"]
            )
        elif kind == "transcript_correction":
            edits = self.corrections.setdefault(event["id"], {})
            key = (event["segment_start"], event["segment_end"], event["text"], event["start"], event["end"])
            if event["replacement"] is None:
                edits.pop(key, None)
            else:
                edits[key] = event["replacement"]
        elif kind == "error":
            self.errors.append(event["message"])
