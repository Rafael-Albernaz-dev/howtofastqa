"""Register only this application's custom GNOME shortcuts."""

import shlex
import sys
from pathlib import Path

from gi.repository import Gio, Gtk

MEDIA = "org.gnome.settings-daemon.plugins.media-keys"
CUSTOM = f"{MEDIA}.custom-keybinding"
PREFIX = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/howtofastqa-"
ACTIONS = {"toggle": "Iniciar ou parar áudio", "capture": "Salvar print"}


def settings_for(action):
    return Gio.Settings.new_with_path(CUSTOM, f"{PREFIX}{action}/")


def current(action):
    return settings_for(action).get_string("binding")


def canonical(value):
    key, modifiers = Gtk.accelerator_parse(value)
    return Gtk.accelerator_name(key, modifiers) if key else ""


def save(action, binding):
    media = Gio.Settings.new(MEDIA)
    paths = list(media.get_strv("custom-keybindings"))
    own = f"{PREFIX}{action}/"
    if binding:
        for path in paths:
            if path != own:
                other = Gio.Settings.new_with_path(CUSTOM, path)
                if canonical(other.get_string("binding")) == binding:
                    raise ValueError(f"Atalho já usado por {other.get_string('name')}.")
        for schema_name in (
            MEDIA, "org.gnome.desktop.wm.keybindings", "org.gnome.shell.keybindings",
            "org.gnome.mutter.keybindings", "org.gnome.mutter.wayland.keybindings",
        ):
            schema = Gio.SettingsSchemaSource.get_default().lookup(schema_name, True)
            if schema is None:
                continue
            group = Gio.Settings.new(schema_name)
            for key in schema.list_keys():
                value = group.get_value(key)
                if value.get_type_string() == "as" and key != "custom-keybindings":
                    if any(canonical(item) == binding for item in value.unpack()):
                        raise ValueError(f"Atalho já reservado pelo GNOME ({key}).")
    entry = settings_for(action)
    if binding:
        script = Path(__file__).with_name("app.py").resolve()
        entry.delay()
        entry.set_string("name", f"HowToFastQA · {ACTIONS[action]}")
        entry.set_string("command", shlex.join((sys.executable, str(script), f"--{action}")))
        entry.set_string("binding", binding)
        entry.apply()
        if own not in paths:
            media.set_strv("custom-keybindings", [*paths, own])
    else:
        if own in paths:
            media.set_strv("custom-keybindings", [path for path in paths if path != own])
        for key in ("name", "command", "binding"):
            entry.reset(key)
    Gio.Settings.sync()
