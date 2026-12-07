#!/usr/bin/python3
"""Install or remove the application for the current GNOME user."""

import argparse
import hashlib
import os
import platform
import shlex
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from howtofastqa.session import DATA, QWEN, atomic_write, xdg_path

QWEN_DOWNLOADS = {
    "speech.zip": (
        "https://github.com/nyosegawa/speech.cpp/releases/download/v0.12.0/speech-0.12.0-linux-x64-cpu.zip",
        "1878b161da41d766d882351377df2c2f51a7da15d99903c2813f71c24cdb8dab",
    ),
    "model.gguf": (
        "https://huggingface.co/sakasegawa/Qwen3-ASR-0.6B-GGUF/resolve/main/Qwen3-ASR-0.6B-Q5_K.gguf",
        "bb75c2612468e1940753a605ab81655d2a139e1a926a9ca721e7f3079787ca90",
    ),
    "vad.gguf": (
        "https://huggingface.co/sakasegawa/silero-vad-GGUF/resolve/main/silero-vad-309K-v6.2-F32.gguf",
        "2fc312514e5fc4fa4ffd02b25c76a4853fa4130e8fb9777d01502183b01238cb",
    ),
}


def prepare_qwen(downloads=None):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("O pacote do Qwen fornecido pelo instalador exige Linux x86-64.")
    QWEN.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=QWEN) as directory:
        staged = Path(directory)
        for name, (url, expected) in QWEN_DOWNLOADS.items():
            package = staged / name
            if downloads is None:
                subprocess.run([
                    "curl", "--fail", "--location", "--retry", "2", "--connect-timeout", "15",
                    "--output", str(package), url,
                ], check=True)
            else:
                shutil.copyfile(downloads / name, package)
            with package.open("rb") as data:
                if hashlib.file_digest(data, "sha256").hexdigest() != expected:
                    raise ValueError(f"Checksum inválido para {name}.")

        with zipfile.ZipFile(staged / "speech.zip") as archive:
            for member in ("speech", "libspeech.so.4"):
                archive.extract(member, staged)
        (staged / "speech").chmod(0o755)
        for origin, target in (
            ("model.gguf", "qwen3-asr-0.6b-q5_k.gguf"),
            ("vad.gguf", "silero-vad.gguf"),
            ("libspeech.so.4", "libspeech.so.4"),
            ("speech", "speech"),
        ):
            os.replace(staged / origin, QWEN / target)
    print("Qwen3-ASR 0.6B pronto para transcrever offline.")


def desktop_exec(path):
    value = str(path).replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("`", "\\`")
    return f'"{value}"'


def desktop(path, launcher, icon, *, background):
    fields = [
        "[Desktop Entry]", "Type=Application", "Name=HowToFastQA",
        "Comment=Gravação e evidências de homologação",
        f"Icon={icon}", "Terminal=false",
        f"Exec={desktop_exec(launcher)}" + (" --background" if background else ""),
    ]
    atomic_write(path, ("\n".join(fields) + "\n").encode())
    path.chmod(0o644)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--uninstall", action="store_true")
    mode.add_argument("--prepare-model", action="store_true")
    parser.add_argument("--configure-defaults", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    code = DATA / "app"
    launcher = Path.home() / ".local/bin/howtofastqa"
    autostart = xdg_path("XDG_CONFIG_HOME", ".config") / "autostart/howtofastqa.desktop"
    menu = DATA.parent / "applications/io.github.howtofastqa.HowToFastQA.desktop"
    if args.prepare_model:
        try:
            prepare_qwen()
        except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
            parser.exit(1, f"Não foi possível preparar o Qwen: {error}\n")
        return
    if args.uninstall:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gio

        sys.path.insert(0, str(root / "howtofastqa"))
        import shortcuts

        for action in shortcuts.ACTIONS:
            shortcuts.save(action, "")
        Gio.Settings.sync()
        for path in (launcher, autostart, menu):
            path.unlink(missing_ok=True)
        if code.is_dir():
            shutil.rmtree(code)
        print(f"HowToFastQA removido. Sessões preservadas em {DATA / 'sessions'}.")
        return

    code.mkdir(parents=True, exist_ok=True)
    for path in (root / "howtofastqa").glob("*.py"):
        atomic_write(code / path.name, path.read_bytes())
    icon = code / "howtofastqa.svg"
    for asset in (root / "howtofastqa").glob("howtofastqa*.svg"):
        destination = code / asset.name
        atomic_write(destination, asset.read_bytes())
        destination.chmod(0o644)
    target = shlex.quote(str(code / "app.py"))
    atomic_write(launcher, f'#!/bin/sh\nexec /usr/bin/python3 {target} "$@"\n'.encode())
    launcher.chmod(0o755)
    desktop(menu, launcher, icon, background=False)
    desktop(autostart, launcher, icon, background=True)
    if args.configure_defaults:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gio

        sys.path.insert(0, str(code))
        import shortcuts

        for action, default in (("toggle", "<Control><Alt><Shift>a"), ("capture", "<Control><Alt><Shift>p")):
            if not shortcuts.current(action):
                try:
                    shortcuts.save(action, shortcuts.canonical(default))
                except ValueError as error:
                    print(f"{shortcuts.ACTIONS[action]}: {error} Configure na janela de preferências.")
        Gio.Settings.sync()
    print(f"HowToFastQA instalado. Abra pelo menu de aplicativos ou por {launcher}.")


if __name__ == "__main__":
    main()
