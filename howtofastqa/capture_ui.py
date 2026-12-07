"""X11 geometry and an in-memory editor for private screenshots."""

import re

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GdkX11, Gio, GLib, Gtk


def active_xid(window_property):
    match = re.search(r"\b0x[0-9a-fA-F]+\b", window_property)
    return int(match[0], 16) if match else 0


def xid_for(window):
    native = window.get_window() if window else None
    return native.get_xid() if isinstance(native, GdkX11.X11Window) else 0


def window_geometry(window_info, root_info):
    def fields(info):
        return {name: int(value) for name, value in re.findall(
            r"^\s*(Absolute upper-left [XY]|Width|Height):\s+(-?\d+)\s*$", info, re.M
        )}

    window, root = fields(window_info), fields(root_info)
    try:
        x, y = window["Absolute upper-left X"], window["Absolute upper-left Y"]
        right = min(x + window["Width"], root["Width"])
        bottom = min(y + window["Height"], root["Height"])
    except KeyError:
        raise ValueError("A geometria da janela ativa não pôde ser lida.") from None
    x, y = max(0, x), max(0, y)
    if right <= x or bottom <= y:
        raise ValueError("A janela ativa está fora da área visível. Use Selecionar região.")
    return f"{right - x}x{bottom - y}+{x}+{y}"


def geometry_values(geometry):
    return tuple(map(int, re.fullmatch(r"(\d+)x(\d+)([+-]\d+)([+-]\d+)", geometry).groups()))


def intersect_geometry(monitor, window):
    width, height, x, y = geometry_values(monitor)
    win_width, win_height, win_x, win_y = geometry_values(window)
    left, top = max(x, win_x), max(y, win_y)
    right, bottom = min(x + width, win_x + win_width), min(y + height, win_y + win_height)
    if right <= left or bottom <= top:
        raise ValueError("A janela ativa está fora do DisplayPort. Mova a janela para o monitor de QA.")
    return f"{right - left}x{bottom - top}{left:+d}{top:+d}"


def mask_pixels(image, masks):
    copy = image.copy()
    for x, y, width, height in masks:
        copy.new_subpixbuf(x, y, width, height).fill(0x000000FF)
    return copy


def review_png(parent, png, *, crop=False):
    stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(png))
    image = GdkPixbuf.Pixbuf.new_from_stream(stream, None)
    width, height = image.get_width(), image.get_height()
    display = Gdk.Display.get_default()
    monitor = display.get_monitor_at_window(parent.get_window()) if parent and parent.get_mapped() else None
    monitor = monitor or display.get_primary_monitor() or display.get_monitor(0)
    workarea = monitor.get_workarea()
    scale = min(1, max(1, workarea.width - 100) / width, max(1, workarea.height - 230) / height)
    preview_width, preview_height = max(1, int(width * scale)), max(1, int(height * scale))
    dialog = Gtk.Dialog(title="Selecionar região" if crop else "Revisar print", transient_for=parent, modal=True)
    dialog.add_button("Cancelar", Gtk.ResponseType.CANCEL)
    undo = dialog.add_button("Desfazer máscara", Gtk.ResponseType.REJECT) if not crop else None
    accept = dialog.add_button("Revisar recorte" if crop else "Salvar print", Gtk.ResponseType.ACCEPT)
    panel = dialog.get_content_area()
    panel.set_border_width(12)
    panel.set_spacing(8)
    panel.pack_start(Gtk.Label(
        label="Arraste para selecionar a região do DisplayPort." if crop else
              "Arraste sobre dados sensíveis para cobri-los antes de salvar.",
        xalign=0, wrap=True,
    ), False, False, 0)
    preview = Gtk.Image()
    pointer = Gtk.EventBox()
    pointer.set_halign(Gtk.Align.CENTER)
    pointer.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
    pointer.add(preview)
    panel.pack_start(pointer, False, False, 0)
    masks = []
    anchor = None

    def paint():
        masked = image
        if crop and masks:
            x, y, w, h = masks[0]
            masked = mask_pixels(image, [
                rect for rect in ((0, 0, width, y), (0, y + h, width, height - y - h),
                                  (0, y, x, h), (x + w, y, width - x - w, h))
                if rect[2] and rect[3]
            ])
        elif masks:
            masked = mask_pixels(image, masks)
        preview.set_from_pixbuf(masked.scale_simple(preview_width, preview_height, GdkPixbuf.InterpType.BILINEAR))
        if crop:
            accept.set_sensitive(bool(masks))
        else:
            undo.set_sensitive(bool(masks))

    def press(_, event):
        nonlocal anchor
        if event.button == Gdk.BUTTON_PRIMARY:
            anchor = event.x, event.y
        return True

    def release(_, event):
        nonlocal anchor
        if anchor is not None and event.button == Gdk.BUTTON_PRIMARY:
            left, right = sorted((anchor[0], event.x))
            top, bottom = sorted((anchor[1], event.y))
            if right - left >= 1 and bottom - top >= 1:
                x = max(0, int(left * width / preview_width))
                y = max(0, int(top * height / preview_height))
                far_x = min(width, int(right * width / preview_width) + 1)
                far_y = min(height, int(bottom * height / preview_height) + 1)
                if far_x > x and far_y > y:
                    if crop:
                        masks.clear()
                    masks.append((x, y, far_x - x, far_y - y))
                    paint()
            anchor = None
        return True

    pointer.connect("button-press-event", press)
    pointer.connect("button-release-event", release)
    paint()
    dialog.show_all()
    try:
        decision = dialog.run()
        while decision == Gtk.ResponseType.REJECT:
            if masks:
                masks.pop()
                paint()
            decision = dialog.run()
        if decision != Gtk.ResponseType.ACCEPT:
            return None
        if not masks:
            return png
        result = image.new_subpixbuf(*masks[0]) if crop else mask_pixels(image, masks)
        success, masked_png = result.save_to_bufferv("png", [], [])
        if not success:
            raise ValueError("Não foi possível gerar o PNG editado.")
        return masked_png
    finally:
        dialog.destroy()
