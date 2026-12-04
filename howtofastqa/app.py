"""HowToFastQA's GNOME indicator and capture controller."""

import argparse
import os
import signal
import sys
import time
import wave
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import AyatanaAppIndicator3 as Indicator, Gdk, Gio, GLib, Gtk

import report
import shortcuts
from session import CONFIG, DATA, Session, atomic_write, monitors, read_json, write_json

APP_ID = "io.github.howtofastqa.HowToFastQA"
ICON_PATH = Path(__file__).with_name("howtofastqa.svg").resolve()
FLAGS = Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE


def spawn(*argv, flags=FLAGS):
    return Gio.Subprocess.new([str(value) for value in argv], flags)


def monitor_options():
    process = spawn("xrandr", "--listactivemonitors")
    _, output, error = process.communicate_utf8(None, None)
    if not process.get_successful():
        raise ValueError(error.strip() or "Não foi possível consultar os monitores.")
    return monitors(output)


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.config = {}
        self.session = None
        self.recorder = None
        self.capture_job = None
        self.transcription_job = None
        self.resume_after_transcription = False
        self.block = None
        self.started = None
        self.stopping = False
        self.window = None
        self.status = "Ocioso"

    def do_startup(self):
        Gtk.Application.do_startup(self)
        self.hold()
        if CONFIG.exists():
            try:
                self.config = read_json(CONFIG)
            except (OSError, ValueError):
                self.status = "Preferências ilegíveis"
        self.indicator = Indicator.Indicator.new(
            APP_ID, str(ICON_PATH), Indicator.IndicatorCategory.APPLICATION_STATUS
        )
        self.indicator.set_status(Indicator.IndicatorStatus.ACTIVE)
        menu = Gtk.Menu()
        self.status_item = Gtk.MenuItem()
        self.status_item.set_sensitive(False)
        menu.append(self.status_item)
        for label, callback in self.menu_actions():
            item = Gtk.MenuItem(label=label)
            item.connect("activate", lambda _, action=callback: self.perform(action))
            menu.append(item)
        menu.show_all()
        self.indicator.set_menu(menu)
        self.set_status(self.status)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, self.request_exit)

    def menu_actions(self):
        return (
            ("Configurar", self.show_window),
            ("Iniciar ou parar áudio", self.toggle),
            ("Salvar print", self.capture),
            ("Transcrever bloco pendente", self.transcribe),
            ("Abrir Markdown", self.open_report),
            ("Abrir pasta da sessão", self.open_session),
            ("Sair", self.request_exit),
        )

    def perform(self, action):
        try:
            action()
        except (OSError, ValueError, GLib.Error) as error:
            self.feedback(str(error), error=True)
            return False
        return True

    def do_command_line(self, command):
        parser = argparse.ArgumentParser(prog="howtofastqa", add_help=False)
        group = parser.add_mutually_exclusive_group()
        for name in ("background", "toggle", "capture", "transcribe", "quit"):
            group.add_argument(f"--{name}", action="store_true")
        try:
            args = parser.parse_args(command.get_arguments()[1:])
        except SystemExit as error:
            return error.code
        if args.background:
            return 0
        action = self.show_window
        if args.toggle:
            action = self.toggle
        if args.capture:
            action = self.capture
        if args.transcribe:
            action = self.transcribe
        if args.quit:
            action = self.request_exit
        return int(not self.perform(action))

    def set_status(self, message):
        self.status = message
        self.status_item.set_label(message)
        self.indicator.set_title(f"HowToFastQA · {message}")
        self.indicator.set_label("● REC" if self.started is not None else "", "")
        if self.window:
            self.status_label.set_text(message)

    def feedback(self, message, error=False):
        if self.window and self.window.get_visible():
            self.feedback_label.set_text(message)
        elif error:
            notification = Gio.Notification.new("HowToFastQA")
            notification.set_body(message)
            self.send_notification("feedback", notification)
        if error:
            print(message, file=sys.stderr, flush=True)

    def request_exit(self):
        if self.recorder or self.capture_job or self.transcription_job:
            self.feedback("Encerre a coleta ou aguarde o processamento antes de sair.", error=True)
            return GLib.SOURCE_REMOVE
        self.quit()
        return GLib.SOURCE_REMOVE

    def new_session(self):
        if self.recorder or self.capture_job or self.transcription_job:
            raise ValueError("Encerre a coleta atual antes de abrir uma nova sessão.")
        title = self.title_entry.get_text().strip()
        if not title:
            raise ValueError("Informe o nome da sessão.")
        self.session = Session.create(title)
        self.set_status(f"Sessão · {self.session.title}")

    def reopen_session(self):
        if self.recorder or self.capture_job or self.transcription_job:
            raise ValueError("Encerre a atividade atual antes de trocar de sessão.")
        root = DATA / "sessions"
        if not root.is_dir():
            raise ValueError("Nenhuma sessão salva.")
        dialog = Gtk.FileChooserDialog(
            title="Abrir sessão", transient_for=self.window, action=Gtk.FileChooserAction.SELECT_FOLDER
        )
        dialog.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        dialog.add_button("Abrir", Gtk.ResponseType.ACCEPT)
        dialog.set_current_folder(str(root))
        result = dialog.run()
        selected = dialog.get_filename()
        dialog.destroy()
        if result == Gtk.ResponseType.ACCEPT and selected:
            folder = Path(selected).resolve()
            if folder.parent != root.resolve() or not (folder / "sessao.json").is_file():
                raise ValueError("Selecione uma pasta de sessão do HowToFastQA.")
            self.session = Session.load(folder)
            self.set_status(f"Sessão · {self.session.title}")

    def open_report(self):
        if not self.session:
            raise ValueError("Nenhuma sessão selecionada.")
        if self.recorder or self.capture_job:
            raise ValueError("Encerre a coleta antes de exportar o Markdown.")
        path = report.export(self.session)
        Gio.AppInfo.launch_default_for_uri(path.as_uri(), None)

    def transcribe(self):
        if not self.session:
            raise ValueError("Nenhuma sessão selecionada.")
        if self.recorder or self.capture_job or self.transcription_job:
            raise ValueError("Encerre a coleta ou aguarde o processamento atual.")
        block = next(
            (item for item in self.session.blocks
             if item["status"] == "ready" and not report.transcript_path(self.session, item).exists()),
            None,
        )
        if block is None:
            raise ValueError("Nenhum bloco fechado aguardando transcrição.")
        python = DATA / "whisper-env/bin/python"
        if not python.is_file() or not (DATA / "whisper-model/model.bin").is_file():
            raise ValueError("Modelo indisponível. Execute install.py --prepare-model.")
        script = Path(__file__).with_name("transcription.py")
        output = report.transcript_path(self.session, block)
        self.transcription_job = spawn(
            "nice", "-n", "10", python, script, self.session.root / block["file"], output
        )
        self.transcription_job.communicate_utf8_async(None, None, self.transcription_finished, output)
        self.set_status(f"Transcrevendo bloco {block['id']:03d}…")

    def transcription_finished(self, process, result, output):
        self.transcription_job = None
        if self.resume_after_transcription:
            self.resume_after_transcription = False
            self.set_status("Transcrição interrompida para gravar")
            self.perform(self.toggle)
            return

        def finish():
            _, _, error = process.communicate_utf8_finish(result)
            if not process.get_successful() or not output.is_file():
                raise ValueError(error.strip().splitlines()[-1] if error.strip() else "Falha na transcrição.")
            report.export(self.session)

        if self.perform(finish):
            self.set_status("Transcrição salva")
        else:
            self.set_status("Falha na transcrição")

    def open_session(self):
        if not self.session:
            raise ValueError("Nenhuma sessão selecionada.")
        Gio.AppInfo.launch_default_for_uri(self.session.root.as_uri(), None)

    def show_window(self):
        if not self.window:
            self.build_window()
        self.window.show_all()
        self.window.present()

    def build_window(self):
        self.window = Gtk.ApplicationWindow(application=self, title="HowToFastQA")
        self.window.set_icon_from_file(str(ICON_PATH))
        self.window.set_default_size(455, -1)
        self.window.connect("delete-event", lambda window, _: window.hide_on_delete())
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=13, border_width=20)
        self.window.add(box)
        self.status_label = Gtk.Label(label=self.status, xalign=0)
        box.pack_start(self.status_label, False, False, 0)

        self.title_entry = Gtk.Entry(placeholder_text="Nome da sessão")
        box.pack_start(self.title_entry, False, False, 0)
        self.add_button(box, "Nova sessão", self.new_session)
        self.add_button(box, "Reabrir sessão", self.reopen_session)
        self.add_button(box, "Iniciar ou parar áudio", self.toggle)
        self.add_button(box, "Transcrever bloco pendente", self.transcribe)
        self.add_button(box, "Abrir Markdown", self.open_report)
        self.add_button(box, "Abrir pasta da sessão", self.open_session)
        self.build_preferences(box)

        self.feedback_label = Gtk.Label(xalign=0, wrap=True, max_width_chars=48)
        box.pack_start(self.feedback_label, False, False, 0)

    def add_button(self, box, label, action):
        button = Gtk.Button(label=label)
        button.connect("clicked", lambda _: self.perform(action))
        box.pack_start(button, False, False, 0)
        return button

    def build_preferences(self, box):
        settings = Gtk.Expander(label="Monitor, microfone e atalhos")
        preferences = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, border_width=8)
        settings.add(preferences)
        box.pack_start(settings, False, False, 0)

        monitor = Gtk.ComboBoxText()
        monitor.append("", "Monitor principal")
        try:
            for name in monitor_options():
                monitor.append(name, name)
        except (GLib.Error, ValueError):
            pass
        selected = self.config.get("monitor", "")
        if not monitor.set_active_id(selected):
            monitor.append(selected, f"{selected} · indisponível")
            monitor.set_active_id(selected)
        monitor.connect("changed", lambda combo: self.perform(
            lambda: self.save_preference("monitor", combo.get_active_id())
        ))
        preferences.pack_start(monitor, False, False, 0)
        microphone = Gtk.Entry(placeholder_text="Microfone padrão do Ubuntu")
        microphone.set_text(self.config.get("microphone", ""))
        microphone.set_tooltip_text("Opcional: serial ou nome do nó PipeWire. Vazio usa a entrada padrão.")
        microphone.connect("activate", lambda field: self.perform(
            lambda: self.save_preference("microphone", field.get_text().strip())
        ))
        preferences.pack_start(microphone, False, False, 0)
        self.add_button(preferences, "Salvar microfone", lambda: self.save_preference(
            "microphone", microphone.get_text().strip()
        ))
        for action, label in shortcuts.ACTIONS.items():
            button = Gtk.Button(label=self.shortcut_label(action, label))
            button.connect("clicked", lambda widget, name=action, text=label: self.perform(
                lambda: self.edit_shortcut(widget, name, text)
            ))
            preferences.pack_start(button, False, False, 0)

    def save_preference(self, key, value):
        config = {**self.config, key: value}
        write_json(CONFIG, config)
        self.config = config
        self.feedback("Preferência salva.")

    def shortcut_label(self, action, label):
        key, modifiers = Gtk.accelerator_parse(shortcuts.current(action))
        return f"{label} · {Gtk.accelerator_get_label(key, modifiers) if key else 'Definir atalho'}"

    def edit_shortcut(self, button, action, label):
        dialog = Gtk.Dialog(title=label, transient_for=self.window, modal=True)
        dialog.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        dialog.add_button("Remover atalho", Gtk.ResponseType.REJECT)
        dialog.get_content_area().pack_start(
            Gtk.Label(label="Pressione um atalho com Ctrl, Alt ou Super.", margin=20),
            True, True, 0,
        )
        chosen = []

        def on_key(_, event):
            modifiers = event.state & Gtk.accelerator_get_default_mod_mask()
            substantial = Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.SUPER_MASK
            if modifiers & substantial and Gtk.accelerator_valid(event.keyval, modifiers):
                chosen.append(Gtk.accelerator_name(Gdk.keyval_to_lower(event.keyval), modifiers))
                dialog.response(Gtk.ResponseType.ACCEPT)
                return True
            return False

        dialog.connect("key-press-event", on_key)
        dialog.show_all()
        result = dialog.run()
        dialog.destroy()
        if result in (Gtk.ResponseType.ACCEPT, Gtk.ResponseType.REJECT):
            shortcuts.save(action, chosen[0] if chosen else "")
            button.set_label(self.shortcut_label(action, label))
            self.feedback("Atalho atualizado.")

    def toggle(self):
        if self.transcription_job:
            if not self.resume_after_transcription:
                self.resume_after_transcription = True
                self.transcription_job.force_exit()
            return
        if self.recorder:
            if not self.stopping:
                self.stopping = True
                self.recorder.send_signal(signal.SIGINT)
                self.set_status("Fechando áudio…")
            return
        if self.capture_job:
            raise ValueError("Aguarde o print anterior.")
        if self.session is None:
            self.session = Session.create("Sessão de QA")
        block = len(self.session.blocks) + 1
        relative = f"audio/bloco-{block:03d}.wav"
        path = self.session.root / relative
        path.parent.mkdir(exist_ok=True)
        self.session.note("block_started", id=block, file=relative)
        argv = ["pw-record", "--rate", "16000", "--channels", "1", "--format", "s16"]
        target = self.config.get("microphone")
        if target:
            argv.extend(("--target", target))
        try:
            recorder = spawn(*argv, path, flags=Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_PIPE)
        except GLib.Error:
            self.session.note("block_stopped", id=block, status="incomplete", duration=0)
            raise
        self.recorder = recorder
        self.block = block
        self.set_status("Abrindo microfone…")
        recorder.communicate_utf8_async(None, None, self.recording_finished, path)
        GLib.timeout_add(40, self.recording_ready, recorder, path, time.monotonic() + 6)

    def recording_ready(self, recorder, path, deadline):
        if self.recorder != recorder or self.stopping:
            return GLib.SOURCE_REMOVE
        try:
            size = path.stat().st_size
        except FileNotFoundError:
            size = 0
        if size > 128:
            self.started = time.monotonic() - (size - 44) / 32000
            self.set_status("Gravando")
            return GLib.SOURCE_REMOVE
        if time.monotonic() > deadline:
            self.feedback("O microfone não entregou amostras. Confira a entrada de áudio.", error=True)
            recorder.force_exit()
            return GLib.SOURCE_REMOVE
        return GLib.SOURCE_CONTINUE

    def recording_finished(self, process, result, path):
        requested = self.stopping
        ready = self.started is not None
        self.recorder = None
        self.started = None
        self.stopping = False
        try:
            _, _, error = process.communicate_utf8_finish(result)
            with wave.open(str(path), "rb") as audio:
                duration = audio.getnframes() / audio.getframerate()
        except (OSError, EOFError, wave.Error, GLib.Error):
            duration = 0
            error = ""
        expected_exit = process.get_successful() or (
            process.get_if_exited() and process.get_exit_status() == 1 and not error.strip()
        )
        complete = requested and ready and duration > 0 and expected_exit
        self.perform(lambda: self.session.note(
            "block_stopped", id=self.block, status="ready" if complete else "incomplete",
            duration=round(duration, 3),
        ))
        self.set_status("Bloco salvo" if complete else "Bloco incompleto")
        if not complete:
            self.feedback(error.strip() or "Confira a entrada de áudio.", error=True)

    def capture(self):
        if self.started is None or self.stopping:
            raise ValueError("Inicie um bloco de áudio antes de salvar o print.")
        if self.capture_job:
            raise ValueError("Já existe um print em andamento.")
        if os.environ.get("XDG_SESSION_TYPE") != "x11":
            raise ValueError("A captura desta versão requer GNOME em X11.")
        options = monitor_options()
        selected = self.config.get("monitor")
        if not selected:
            selected = next((name for name, (_, primary) in options.items() if primary), None)
        if selected not in options:
            raise ValueError("Monitor indisponível. Selecione um monitor nas preferências.")
        elapsed = round(time.monotonic() - self.started, 3)
        index = len(self.session.prints) + 1
        relative = f"evidencias/{index:03d}.png"
        self.capture_job = spawn("flameshot", "full", "--region", options[selected][0], "--raw")
        self.capture_job.communicate_async(None, None, self.capture_finished,
                                           (relative, self.block, elapsed, selected))

    def capture_finished(self, process, result, metadata):
        self.capture_job = None
        relative, block, elapsed, monitor = metadata

        def save():
            _, output, errors = process.communicate_finish(result)
            png = output.get_data()
            if not process.get_successful() or not png.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError(errors.get_data().decode(errors="replace").strip() or "O Flameshot não retornou um PNG.")
            atomic_write(self.session.root / relative, png)
            self.session.note("print_saved", file=relative, id=block, offset=elapsed, monitor=monitor)
            self.feedback(f"Print salvo · {Path(relative).name}")

        if self.perform(save) and self.started is not None and not self.stopping:
            self.set_status(f"Gravando · print {Path(relative).stem} salvo")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] in ("-h", "--help"):
        print("howtofastqa [--background | --toggle | --capture | --transcribe | --quit]")
        raise SystemExit(0)
    os.umask(0o077)
    raise SystemExit(App().run(sys.argv))
