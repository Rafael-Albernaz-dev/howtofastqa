#!/usr/bin/python3
"""Install or remove the application for the current GNOME user."""

import argparse
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from howtofastqa.session import DATA, atomic_write, xdg_path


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
        environment = DATA / "whisper-env"
        python = environment / "bin/python"
        if not python.is_file():
            subprocess.run([sys.executable, "-m", "venv", str(environment)], check=True)
        subprocess.run([
            str(python), "-m", "pip", "install", "-r", str(root / "requirements-transcription.txt"),
        ], check=True)
        subprocess.run([
            str(python), str(root / "howtofastqa/transcription.py"), "--prepare",
        ], check=True)
        print("Modelo base pronto para transcrição offline.")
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
    atomic_write(icon, (root / "howtofastqa" / icon.name).read_bytes())
    icon.chmod(0o644)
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
