import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

try:
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, Gtk
except (ImportError, ValueError) as error:
    raise unittest.SkipTest("GTK3 indisponível") from error

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "howtofastqa"))
import shortcuts


class ShortcutEditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not Gtk.init_check()[0]:
            raise unittest.SkipTest("Execute com xvfb-run para testar o seletor GTK")

    def setUp(self):
        self.on_saved = Mock()
        with patch.object(shortcuts, "current", return_value=""):
            self.editor = shortcuts.ShortcutEditor(None, "toggle", self.on_saved)
        self.addCleanup(self.editor.destroy)

    def press(self, key, modifiers=Gdk.ModifierType(0), *, is_modifier=False):
        event = SimpleNamespace(keyval=key, state=modifiers, is_modifier=is_modifier)
        self.editor.key_pressed(self.editor.field, event)

    def test_preview_is_progressive_and_is_written_only_after_confirmation(self):
        ctrl = Gdk.ModifierType.CONTROL_MASK
        alt = Gdk.ModifierType.MOD1_MASK
        with patch.object(shortcuts, "save") as save:
            self.press(Gdk.KEY_Control_L, is_modifier=True)
            self.assertEqual(self.editor.field.get_text(), "Ctrl")
            self.press(Gdk.KEY_Alt_L, ctrl, is_modifier=True)
            self.assertEqual(self.editor.field.get_text(), "Ctrl + Alt")
            self.assertFalse(self.editor.get_widget_for_response(Gtk.ResponseType.ACCEPT).get_sensitive())
            self.press(Gdk.KEY_z, ctrl | alt)
            self.assertEqual(self.editor.field.get_text(), "Ctrl + Alt + Z")
            save.assert_not_called()
            self.editor.response(Gtk.ResponseType.ACCEPT)
            save.assert_called_once_with("toggle", shortcuts.canonical("<Ctrl><Alt>z"))
            self.on_saved.assert_called_once()

    def test_conflict_keeps_the_combination_available_for_correction(self):
        self.press(Gdk.KEY_z, Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK)
        with patch.object(shortcuts, "save", side_effect=ValueError("Atalho em uso.")):
            self.editor.response(Gtk.ResponseType.ACCEPT)
        self.assertEqual(self.editor.field.get_text(), "Ctrl + Alt + Z")
        self.assertEqual(self.editor.error.get_text(), "Atalho em uso.")
        self.on_saved.assert_not_called()
