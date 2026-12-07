"""Register only this application's custom GNOME shortcuts."""

import shlex
import sys
from pathlib import Path

import gi

gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk

MEDIA = "org.gnome.settings-daemon.plugins.media-keys"
CUSTOM = f"{MEDIA}.custom-keybinding"
PREFIX = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/howtofastqa-"
ACTIONS = {
    "toggle": "Iniciar ou parar áudio",
    "capture": "Salvar print",
    "region": "Selecionar região",
    "window": "Capturar janela ativa",
    "finding": "Marcar achado",
}
MODIFIERS = {
    Gdk.KEY_Control_L: Gdk.ModifierType.CONTROL_MASK,
    Gdk.KEY_Control_R: Gdk.ModifierType.CONTROL_MASK,
    Gdk.KEY_Alt_L: Gdk.ModifierType.MOD1_MASK,
    Gdk.KEY_Alt_R: Gdk.ModifierType.MOD1_MASK,
    Gdk.KEY_Shift_L: Gdk.ModifierType.SHIFT_MASK,
    Gdk.KEY_Shift_R: Gdk.ModifierType.SHIFT_MASK,
    Gdk.KEY_Super_L: Gdk.ModifierType.SUPER_MASK,
    Gdk.KEY_Super_R: Gdk.ModifierType.SUPER_MASK,
}
REQUIRED_MODIFIERS = (
    Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.SUPER_MASK
)


def settings_for(action):
    return Gio.Settings.new_with_path(CUSTOM, f"{PREFIX}{action}/")


def current(action):
    return settings_for(action).get_string("binding")


def canonical(value):
    key, modifiers = Gtk.accelerator_parse(value)
    return Gtk.accelerator_name(key, modifiers) if key else ""


def combination_label(key, modifiers):
    prefix = Gtk.accelerator_get_label(0, modifiers).replace("+", " + ")
    suffix = Gtk.accelerator_get_label(key, 0) if key else ""
    return " + ".join(part for part in (prefix, suffix) if part)


class ShortcutEditor(Gtk.Dialog):
    def __init__(self, parent, action, on_saved):
        super().__init__(title=ACTIONS[action], transient_for=parent, modal=True, destroy_with_parent=True)
        self.action = action
        self.on_saved = on_saved
        self.binding = ""
        self.add_button("Remover atalho", Gtk.ResponseType.REJECT)
        self.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        self.add_button("Salvar", Gtk.ResponseType.ACCEPT)
        self.set_default_response(Gtk.ResponseType.ACCEPT)
        self.set_response_sensitive(Gtk.ResponseType.ACCEPT, False)
        self.connect("response", self.finish)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, border_width=16)
        self.get_content_area().pack_start(content, True, True, 0)
        hint = Gtk.Label(label="Pressione as teclas juntas, por exemplo Ctrl + Alt + Z.", xalign=0)
        content.pack_start(hint, False, False, 0)
        self.field = Gtk.Entry(editable=False, placeholder_text="Pressione um atalho", activates_default=True)
        self.field.get_accessible().set_name("Combinação do atalho")
        self.field.set_text(combination_label(*Gtk.accelerator_parse(current(action))))
        self.field.connect("key-press-event", self.key_pressed)
        self.field.connect("key-release-event", self.key_released)
        content.pack_start(self.field, False, False, 0)
        self.error = Gtk.Label(xalign=0, wrap=True, max_width_chars=45)
        content.pack_start(self.error, False, False, 0)
        self.set_focus(self.field)

    def update_preview(self, key, modifiers):
        self.binding = (
            Gtk.accelerator_name(key, modifiers)
            if key and modifiers & REQUIRED_MODIFIERS and Gtk.accelerator_valid(key, modifiers)
            else ""
        )
        self.field.set_text(combination_label(key, modifiers))
        self.set_response_sensitive(Gtk.ResponseType.ACCEPT, bool(self.binding))
        self.error.set_text("")

    def key_pressed(self, _, event):
        key = Gdk.keyval_to_lower(event.keyval)
        modifiers = event.state & Gtk.accelerator_get_default_mod_mask()
        if key in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab) and not modifiers & REQUIRED_MODIFIERS:
            return False
        if not modifiers and key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Escape):
            return False
        if key in MODIFIERS:
            self.update_preview(0, modifiers | MODIFIERS[key])
        elif not event.is_modifier:
            self.update_preview(key, modifiers)
        return True

    def key_released(self, _, event):
        modifier = MODIFIERS.get(event.keyval)
        if not self.binding and modifier is not None:
            modifiers = event.state & Gtk.accelerator_get_default_mod_mask()
            self.update_preview(0, modifiers & ~modifier)
        return False

    def finish(self, _, response):
        if response == Gtk.ResponseType.ACCEPT and not self.binding:
            return
        if response in (Gtk.ResponseType.ACCEPT, Gtk.ResponseType.REJECT):
            try:
                save(self.action, self.binding if response == Gtk.ResponseType.ACCEPT else "")
            except (ValueError, GLib.Error) as error:
                self.error.set_text(str(error))
                return
            self.on_saved()
        self.destroy()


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
