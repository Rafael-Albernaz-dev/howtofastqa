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
        r"^\s*\d+:\s+([+*]*)(\S+)\s+(\d+)/\d+x(\d+)/\d+(\+\d+|-\d+)(\+\d+|-\d+)",
        re.MULTILINE,
    )
    return {
        name: (f"{width}x{height}{x}{y}", "*" in flags)
        for flags, name, width, height, x, y in pattern.findall(output)
    }


class Session:
    def __init__(self, root, title):
        self.root = root
        self.title = title
        self.blocks = []
        self.prints = []
        self.errors = []

    @classmethod
    def create(cls, title):
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        root = DATA / "sessions" / f"{stamp}-{uuid4().hex[:6]}"
        root.mkdir(parents=True, mode=0o700)
        session = cls(root, title)
        write_json(root / "sessao.json", {"version": 1, "title": title, "created_at": now()})
        return session

    @classmethod
    def load(cls, root):
        session = cls(root, read_json(root / "sessao.json")["title"])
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
        elif kind == "block_stopped":
            block = next(block for block in self.blocks if block["id"] == event["id"])
            block.update(status=event["status"], duration=event["duration"])
        elif kind == "transcription_result":
            block = next(block for block in self.blocks if block["id"] == event["id"])
            block["transcription_error"] = event.get("error")
        elif kind == "print_saved":
            self.prints.append(event)
        elif kind == "error":
            self.errors.append(event["message"])
