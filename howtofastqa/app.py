"""HowToFastQA's GNOME indicator and capture controller."""

import argparse
import json
import os
import re
import signal
import sys
import time
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import AyatanaAppIndicator3 as Indicator, Gdk, Gio, GLib, Gtk

import report
import shortcuts
from glossary import parse_glossary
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


def window_overlaps_capture(window, geometry):
    if not window or not window.get_mapped():
        return False
    width, height, left, top = map(int, re.fullmatch(
        r"(\d+)x(\d+)([+-]\d+)([+-]\d+)", geometry
    ).groups())
    frame = window.get_window().get_frame_extents()
    scale = window.get_scale_factor()
    return (
        frame.x * scale < left + width
        and (frame.x + frame.width) * scale > left
        and frame.y * scale < top + height
        and (frame.y + frame.height) * scale > top
    )


def audio_sources(output):
    sources = []
    for item in json.loads(output):
        props = (item.get("info") or {}).get("props", {})
        kind = props.get("media.class")
        name = props.get("node.name")
        if not name or kind not in ("Audio/Source", "Audio/Source/Virtual"):
            continue
        description = props.get("node.description") or props.get("node.nick") or name
        label = f"{description} · virtual" if kind.endswith("/Virtual") else description
        sources.append((name, label))
    return sources


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.config = {}
        self.session = None
        self.recorder = None
        self.capture_pending = False
        self.transcription_job = None
        self.progress_directory = None
        self.progress_source = None
        self.transcription_percent = None
        self.transcribe_on_pause = False
        self.resume_after_transcription = False
        self.block = None
        self.started = None
        self.stopped_elapsed = 0
        self.clock_source = None
        self.stopping = False
        self.window = None
        self.status = "Ocioso"

    def do_startup(self):
        Gtk.Application.do_startup(self)
        self.hold()
        if CONFIG.exists():
            try:
                self.config = read_json(CONFIG)
                recent = self.config.get("last_session")
                if recent and Path(recent).name == recent:
                    folder = DATA / "sessions" / recent
                    if (folder / "sessao.json").is_file():
                        self.session = Session.load(folder)
                        self.status = f"Sessão · {self.session.title}"
            except (OSError, ValueError):
                self.status = "Não foi possível carregar as preferências ou a sessão"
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
            ("Tentar transcrição pendente", self.transcribe),
            ("Retranscrever bloco", self.retranscribe),
            ("Abrir Markdown", self.open_report),
            ("Copiar Markdown", self.copy_report),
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
            self.update_recording_controls()
            self.update_recording_clock()

    def update_recording_controls(self):
        if self.window:
            self.play_button.set_sensitive(not (self.recorder or self.capture_pending or self.resume_after_transcription))
            self.pause_button.set_sensitive(bool(self.recorder and not self.stopping))
            self.capture_button.set_sensitive(
                self.started is not None and not self.stopping and not self.capture_pending
            )

    def recording_elapsed(self):
        if self.started is not None and not self.stopping:
            return max(0, time.monotonic() - self.started)
        if self.stopping:
            return self.stopped_elapsed
        if self.session and self.session.blocks:
            return self.session.blocks[-1].get("duration", 0)
        return 0

    def update_recording_clock(self):
        if self.window:
            minutes, seconds = divmod(int(self.recording_elapsed()), 60)
            hours, minutes = divmod(minutes, 60)
            clock = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
            self.clock_label.set_text(f"Tempo de gravação · {clock}")
        return GLib.SOURCE_CONTINUE

    def stop_recording_clock(self):
        if self.clock_source is not None:
            GLib.source_remove(self.clock_source)
            self.clock_source = None

    def feedback(self, message, error=False, notify=False):
        if self.window and self.window.get_visible():
            self.feedback_label.set_text(message)
        elif error or notify:
            notification = Gio.Notification.new("HowToFastQA")
            notification.set_body(message)
            self.send_notification("feedback", notification)
        if error:
            print(message, file=sys.stderr, flush=True)

    def request_exit(self):
        if self.recorder or self.capture_pending or self.transcription_job:
            self.feedback("Encerre a coleta ou aguarde o processamento antes de sair.", error=True)
            return GLib.SOURCE_REMOVE
        self.quit()
        return GLib.SOURCE_REMOVE

    def new_session(self):
        if self.recorder or self.capture_pending or self.transcription_job:
            raise ValueError("Encerre a coleta atual antes de abrir uma nova sessão.")
        title = self.title_entry.get_text().strip()
        if not title:
            raise ValueError("Informe o nome da sessão.")
        self.select_session(Session.create(title))

    def select_session(self, session):
        self.session = session
        self.transcribe_on_pause = False
        self.show_transcription_progress(None)
        config = {**self.config, "last_session": session.root.name}
        write_json(CONFIG, config)
        self.config = config
        self.set_status(f"Sessão · {session.title}")

    def reopen_session(self):
        if self.recorder or self.capture_pending or self.transcription_job:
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
            self.select_session(Session.load(folder))

    def export_report(self):
        if not self.session:
            raise ValueError("Nenhuma sessão selecionada.")
        if self.recorder or self.capture_pending:
            raise ValueError("Encerre a coleta antes de exportar o Markdown.")
        return report.export(self.session)

    def open_report(self):
        Gio.AppInfo.launch_default_for_uri(self.export_report().as_uri(), None)

    def copy_report(self):
        text = self.export_report().read_text(encoding="utf-8")
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clipboard.set_text(text, -1)
        clipboard.store()
        self.feedback("Markdown copiado para a área de transferência.", notify=True)

    def pending_block(self):
        return next(
            (item for item in reversed(self.session.blocks)
             if item["status"] == "ready" and not report.transcript_path(self.session, item).exists()),
            None,
        )

    def process_paused_blocks(self):
        if not self.transcribe_on_pause or self.recorder or self.capture_pending or self.transcription_job:
            return
        if self.pending_block() is None:
            self.transcribe_on_pause = False
        elif not self.perform(self.transcribe):
            self.transcribe_on_pause = False
            self.set_status("Transcrição pendente · tente novamente")

    def check_transcription_session(self):
        if not self.session:
            raise ValueError("Nenhuma sessão selecionada.")
        if self.recorder or self.capture_pending or self.transcription_job:
            raise ValueError("Encerre a coleta ou aguarde o processamento atual.")

    def transcribe(self):
        self.check_transcription_session()
        block = self.pending_block()
        if block is None:
            raise ValueError("Nenhum bloco fechado aguardando transcrição.")
        self.start_transcription(block)

    def retranscribe(self):
        self.check_transcription_session()
        session = self.session
        blocks = [block for block in reversed(session.blocks) if block["status"] == "ready"]
        if not blocks:
            raise ValueError("Nenhum bloco fechado para retranscrever.")
        dialog = Gtk.Dialog(title="Retranscrever bloco", transient_for=self.window, modal=True)
        dialog.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        dialog.add_button("Retranscrever", Gtk.ResponseType.ACCEPT)
        choices = Gtk.ComboBoxText()
        for block in blocks:
            duration = report.timecode(block["duration"])
            choices.append_text(f"Bloco {block['id']:03d} · {duration}")
        choices.set_active(0)
        dialog.get_content_area().pack_start(choices, False, False, 12)
        dialog.show_all()
        result = dialog.run()
        selected = choices.get_active()
        dialog.destroy()
        if result == Gtk.ResponseType.ACCEPT and selected >= 0:
            self.check_transcription_session()
            if self.session is not session:
                raise ValueError("A sessão mudou. Selecione o bloco novamente.")
            self.start_transcription(blocks[selected])

    def start_transcription(self, block):
        try:
            script = Path(__file__).with_name("transcription.py")
            output = report.transcript_path(self.session, block)
            self.progress_directory = TemporaryDirectory(prefix="howtofastqa-progress-")
            progress_file = Path(self.progress_directory.name) / "percent"
            self.transcription_job = spawn(
                "nice", "-n", "10", sys.executable, script, self.session.root / block["file"], output,
                "--progress-file", progress_file
            )
        except (OSError, ValueError, GLib.Error) as error:
            self.stop_progress_monitor()
            self.transcription_failed(block, str(error))
            return
        self.show_transcription_progress(0)
        self.progress_source = GLib.timeout_add(200, self.read_transcription_progress, progress_file)
        self.transcription_job.communicate_utf8_async(
            None, None, self.transcription_finished, (block, output)
        )
        self.set_status(f"Qwen local · transcrevendo bloco {block['id']:03d}…")
        self.feedback(f"Processando o bloco {block['id']:03d} neste computador.")

    def show_transcription_progress(self, percent):
        self.transcription_percent = percent
        if self.window:
            if percent is None:
                self.progress_bar.hide()
                return
            self.progress_bar.set_fraction(percent / 100)
            text = "Preparando Qwen · 0%" if percent == 0 else f"Transcrição · {percent}%"
            self.progress_bar.set_text(text)
            self.progress_bar.show()

    def read_transcription_progress(self, path):
        try:
            percent = int(path.read_text(encoding="ascii"))
        except (OSError, ValueError):
            return GLib.SOURCE_CONTINUE
        if self.transcription_percent < percent < 100:
            self.show_transcription_progress(percent)
        return GLib.SOURCE_CONTINUE

    def stop_progress_monitor(self):
        if self.progress_source is not None:
            GLib.source_remove(self.progress_source)
            self.progress_source = None
        if self.progress_directory is not None:
            self.progress_directory.cleanup()
            self.progress_directory = None

    def transcription_failed(self, block, message):
        self.transcribe_on_pause = False
        self.show_transcription_progress(None)
        self.set_status(f"Bloco {block['id']:03d} · falha na transcrição")
        self.feedback(message, error=True)
        self.perform(lambda: self.session.note("transcription_result", id=block["id"], error=message))
        self.perform(lambda: report.export(self.session))

    def transcription_finished(self, process, result, job):
        self.transcription_job = None
        self.stop_progress_monitor()
        if self.resume_after_transcription:
            self.resume_after_transcription = False
            self.show_transcription_progress(None)
            self.set_status("Transcrição interrompida para gravar")
            self.perform(self.start_recording)
            return

        block, output = job
        try:
            _, _, error = process.communicate_utf8_finish(result)
            if not process.get_successful() or not output.is_file():
                raise ValueError(error.strip().splitlines()[-1] if error.strip() else "Falha na transcrição.")
        except (OSError, ValueError, GLib.Error) as error:
            self.transcription_failed(block, str(error))
            return
        self.show_transcription_progress(100)
        if not self.perform(lambda: self.finish_report(block)):
            self.transcribe_on_pause = False
            self.set_status("Transcrição salva · falha ao atualizar o Markdown")
            return
        self.set_status(f"Bloco {block['id']:03d} · Markdown atualizado")
        self.feedback(f"Bloco {block['id']:03d} transcrito. O Markdown foi atualizado.", notify=True)
        self.process_paused_blocks()

    def finish_report(self, block):
        if block.get("transcription_error"):
            self.session.note("transcription_result", id=block["id"])
        report.export(self.session)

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
        self.status_label = Gtk.Label(label=self.status, xalign=0, wrap=True, max_width_chars=31)
        header = Gtk.Box(spacing=12)
        header.pack_start(self.status_label, True, True, 0)
        self.clock_label = Gtk.Label(xalign=1)
        header.pack_start(self.clock_label, False, False, 0)
        box.pack_start(header, False, False, 0)
        self.progress_bar = Gtk.ProgressBar(show_text=True, no_show_all=True)
        box.pack_start(self.progress_bar, False, False, 0)

        self.title_entry = Gtk.Entry(placeholder_text="Nome da sessão")
        box.pack_start(self.title_entry, False, False, 0)
        self.add_button(box, "Nova sessão", self.new_session)
        self.add_button(box, "Reabrir sessão", self.reopen_session)
        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, homogeneous=True, spacing=8)
        self.play_button = self.add_button(controls, "Gravar", self.start_recording, icon="media-playback-start-symbolic")
        self.pause_button = self.add_button(controls, "Pausar", self.pause_recording, icon="media-playback-pause-symbolic")
        self.capture_button = self.add_button(
            controls, "Tirar print", lambda: self.capture(from_window=True), icon="camera-photo-symbolic"
        )
        box.pack_start(controls, False, False, 0)
        self.add_button(box, "Tentar transcrição pendente", self.transcribe)
        self.add_button(box, "Retranscrever bloco", self.retranscribe)
        report_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, homogeneous=True, spacing=8)
        self.add_button(report_actions, "Abrir Markdown", self.open_report)
        self.add_button(report_actions, "Copiar Markdown", self.copy_report, icon="edit-copy-symbolic")
        box.pack_start(report_actions, False, False, 0)
        self.add_button(box, "Abrir pasta da sessão", self.open_session)
        self.add_button(box, "Glossário da transcrição", self.edit_vocabulary)
        self.build_preferences(box)

        self.feedback_label = Gtk.Label(xalign=0, wrap=True, max_width_chars=48)
        box.pack_start(self.feedback_label, False, False, 0)
        self.update_recording_controls()
        self.update_recording_clock()
        self.show_transcription_progress(self.transcription_percent)

    def add_button(self, box, label, action, *, icon=None):
        button = Gtk.Button(label=label)
        if icon:
            button.set_image(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.BUTTON))
            button.set_always_show_image(True)
        button.connect("clicked", lambda _: self.perform(action))
        box.pack_start(button, False, False, 0)
        return button

    def edit_vocabulary(self):
        dialog = Gtk.Dialog(title="Glossário da transcrição", transient_for=self.window, modal=True)
        dialog.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        dialog.add_button("Salvar", Gtk.ResponseType.ACCEPT)
        dialog.set_default_size(440, -1)
        fields = dialog.get_content_area()
        fields.set_border_width(12)
        fields.set_spacing(8)
        fields.pack_start(Gtk.Label(
            label="Separe os termos por ponto e vírgula (;) ou coloque um por linha.",
            wrap=True, xalign=0,
        ), False, False, 0)
        editor = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        buffer = editor.get_buffer()
        buffer.set_text("; ".join(self.config.get("transcription_vocabulary", [])))
        scroll = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN, min_content_height=105)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.add(editor)
        fields.pack_start(scroll, True, True, 0)
        status = Gtk.Label(
            label="Exemplo: PPPoE; VLAN; Device Settings", xalign=0, wrap=True,
        )

        def import_file():
            chooser = Gtk.FileChooserDialog(
                title="Importar glossário Markdown", transient_for=dialog, action=Gtk.FileChooserAction.OPEN
            )
            chooser.add_button("Cancelar", Gtk.ResponseType.CANCEL)
            chooser.add_button("Importar", Gtk.ResponseType.ACCEPT)
            markdown = Gtk.FileFilter()
            markdown.set_name("Markdown (*.md)")
            markdown.add_pattern("*.[mM][dD]")
            chooser.add_filter(markdown)
            confirmed = chooser.run() == Gtk.ResponseType.ACCEPT
            filename = chooser.get_filename()
            chooser.destroy()
            if not (confirmed and filename):
                return
            path = Path(filename)
            try:
                terms = parse_glossary(path.read_text(encoding="utf-8-sig"))
            except (OSError, UnicodeError):
                status.set_text("Não foi possível ler o arquivo .md. Confira se ele está em UTF-8.")
                return
            if not terms:
                status.set_text("O arquivo não contém termos. Mantenha um termo por linha ou use ponto e vírgula.")
                return
            buffer.set_text("; ".join(terms))
            status.set_text(f"{path.name} · {len(terms)} termos importados. Clique em Salvar para aplicar.")

        self.add_button(fields, "Importar arquivo .md", import_file)
        fields.pack_start(status, False, False, 0)
        dialog.show_all()
        result = dialog.run()
        terms = parse_glossary(buffer.get_text(*buffer.get_bounds(), False))
        dialog.destroy()
        if result == Gtk.ResponseType.ACCEPT:
            self.save_preference("transcription_vocabulary", terms)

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
        microphone = Gtk.ComboBoxText()
        microphone.append("", "Carregando entradas de áudio…")
        microphone.set_active(0)
        microphone.set_sensitive(False)
        preferences.pack_start(microphone, False, False, 0)
        self.perform(lambda: self.load_microphones(microphone))
        for action, label in shortcuts.ACTIONS.items():
            button = Gtk.Button(label=self.shortcut_label(action, label))
            button.connect("clicked", lambda widget, name=action, text=label: self.perform(
                lambda: self.edit_shortcut(widget, name, text)
            ))
            preferences.pack_start(button, False, False, 0)

    def load_microphones(self, combo):
        process = spawn("pw-dump")
        process.communicate_utf8_async(None, None, self.microphones_loaded, combo)

    def microphones_loaded(self, process, result, combo):
        def populate():
            _, output, error = process.communicate_utf8_finish(result)
            if not process.get_successful():
                raise ValueError(error.strip() or "Não foi possível listar as entradas de áudio.")
            sources = audio_sources(output)
            combo.remove_all()
            combo.append("", "Microfone padrão do Ubuntu")
            for name, label in sources:
                combo.append(name, label)
            selected = self.config.get("microphone", "")
            if not combo.set_active_id(selected):
                combo.append(selected, f"{selected} · indisponível")
                combo.set_active_id(selected)
            combo.connect("changed", lambda widget: self.perform(
                lambda: self.save_preference("microphone", widget.get_active_id())
            ))
            combo.set_sensitive(True)

        if not self.perform(populate):
            combo.remove_all()
            combo.append("", "Entradas de áudio indisponíveis")
            combo.set_active(0)

    def save_preference(self, key, value):
        config = {**self.config, key: value}
        write_json(CONFIG, config)
        self.config = config
        self.feedback("Preferência salva.")

    def shortcut_label(self, action, label):
        key, modifiers = Gtk.accelerator_parse(shortcuts.current(action))
        return f"{label} · {shortcuts.combination_label(key, modifiers) if key else 'Definir atalho'}"

    def edit_shortcut(self, button, action, label):
        def update_button():
            button.set_label(self.shortcut_label(action, label))
            self.feedback("Atalho atualizado.")

        dialog = shortcuts.ShortcutEditor(self.window, action, update_button)
        dialog.show_all()
        dialog.present()

    def toggle(self):
        if self.recorder:
            self.pause_recording()
        else:
            self.start_recording()

    def pause_recording(self):
        if self.recorder and not self.stopping:
            self.stopped_elapsed = self.recording_elapsed()
            self.stopping = True
            self.stop_recording_clock()
            self.recorder.send_signal(signal.SIGINT)
            self.set_status("Fechando áudio…")

    def start_recording(self):
        if self.recorder:
            return
        if self.capture_pending:
            raise ValueError("Aguarde o print anterior.")
        self.transcribe_on_pause = False
        if self.transcription_job:
            if not self.resume_after_transcription:
                self.resume_after_transcription = True
                self.transcription_job.send_signal(signal.SIGTERM)
                self.update_recording_controls()
            return
        if self.session is None:
            self.select_session(Session.create("Sessão de QA"))
        self.show_transcription_progress(None)
        block = len(self.session.blocks) + 1
        relative = f"audio/bloco-{block:03d}.wav"
        path = self.session.root / relative
        path.parent.mkdir(exist_ok=True)
        argv = ["pw-record", "--rate", "16000", "--channels", "1", "--format", "s16"]
        target = self.config.get("microphone")
        self.session.note("block_started", id=block, file=relative, source=target or "default")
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
            self.clock_source = GLib.timeout_add(200, self.update_recording_clock)
            return GLib.SOURCE_REMOVE
        if time.monotonic() > deadline:
            self.feedback("O microfone não entregou amostras. Confira a entrada de áudio.", error=True)
            recorder.force_exit()
            return GLib.SOURCE_REMOVE
        return GLib.SOURCE_CONTINUE

    def recording_finished(self, process, result, path):
        requested = self.stopping
        ready = self.started is not None
        self.stop_recording_clock()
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
        self.set_status("Pausado" if complete else "Bloco incompleto")
        self.transcribe_on_pause = complete
        if not complete:
            self.feedback(error.strip() or "Confira a entrada de áudio.", error=True)
        self.process_paused_blocks()

    def capture(self, *, from_window=False):
        if self.started is None or self.stopping:
            raise ValueError("Inicie um bloco de áudio antes de salvar o print.")
        if self.capture_pending:
            raise ValueError("Já existe um print em andamento.")
        if os.environ.get("XDG_SESSION_TYPE") != "x11":
            raise ValueError("A captura desta versão requer GNOME em X11.")
        options = monitor_options()
        selected = self.config.get("monitor")
        if not selected:
            selected = next((name for name, (_, primary) in options.items() if primary), None)
        if selected not in options:
            raise ValueError("Monitor indisponível. Selecione um monitor nas preferências.")
        elapsed = round(self.recording_elapsed(), 3)
        index = len(self.session.prints) + 1
        relative = f"evidencias/{index:03d}.png"
        geometry = options[selected][0]
        self.capture_pending = True
        self.update_recording_controls()
        restore = None
        if from_window and window_overlaps_capture(self.window, geometry):
            restore = (self.window, self.window.props.opacity)
            self.window.props.opacity = 0
        metadata = (relative, self.block, elapsed, selected, restore)
        if restore:
            GLib.timeout_add(75, self.start_capture, geometry, metadata)
        else:
            self.start_capture(geometry, metadata)

    def restore_capture_controls(self, restore):
        self.capture_pending = False
        if restore:
            window, opacity = restore
            window.props.opacity = opacity
        self.update_recording_controls()

    def start_capture(self, geometry, metadata):
        try:
            process = spawn("flameshot", "full", "--region", geometry, "--raw")
        except (OSError, GLib.Error) as error:
            self.restore_capture_controls(metadata[-1])
            self.feedback(str(error), error=True)
            self.process_paused_blocks()
        else:
            process.communicate_async(None, None, self.capture_finished, metadata)
        return GLib.SOURCE_REMOVE

    def capture_finished(self, process, result, metadata):
        relative, block, elapsed, monitor, restore = metadata
        self.restore_capture_controls(restore)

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
        self.process_paused_blocks()


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] in ("-h", "--help"):
        print("howtofastqa [--background | --toggle | --capture | --transcribe | --quit]")
        raise SystemExit(0)
    os.umask(0o077)
    raise SystemExit(App().run(sys.argv))
