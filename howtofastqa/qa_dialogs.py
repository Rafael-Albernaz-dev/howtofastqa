"""GTK forms for session context, QA evidence, and transcript review."""

from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

import qa
import report
from session import ENVIRONMENT_FIELDS, FINDING_CATEGORIES, read_json


def form(parent, title, accept="Salvar"):
    dialog = Gtk.Dialog(title=title, transient_for=parent, modal=True)
    dialog.add_button("Cancelar", Gtk.ResponseType.CANCEL)
    dialog.add_button(accept, Gtk.ResponseType.ACCEPT)
    dialog.set_default_size(500, -1)
    panel = dialog.get_content_area()
    panel.set_spacing(8)
    panel.set_border_width(12)
    return dialog, panel


def field(panel, label, value=""):
    panel.pack_start(Gtk.Label(label=label, xalign=0), False, False, 0)
    entry = Gtk.Entry(text=value)
    panel.pack_start(entry, False, False, 0)
    return entry


def show(dialog):
    dialog.show_all()
    return dialog.run() == Gtk.ResponseType.ACCEPT


def environment(parent, values):
    dialog, panel = form(parent, "Ambiente da sessão")
    entries = {
        key: field(panel, label, values.get(key, ""))
        for key, label in ENVIRONMENT_FIELDS.items() if key != "tunnel"
    }
    panel.pack_start(Gtk.Label(label="Túnel", xalign=0), False, False, 0)
    tunnel = Gtk.ComboBoxText()
    for value in ("Não informado", "Ativo", "Inativo"):
        tunnel.append(value, value)
    tunnel.set_active(0)
    tunnel.set_active_id(values.get("tunnel", "Não informado"))
    panel.pack_start(tunnel, False, False, 0)
    try:
        if show(dialog):
            return {**{key: entry.get_text().strip() for key, entry in entries.items()},
                    "tunnel": tunnel.get_active_id()}
    finally:
        dialog.destroy()


def load_checklist(parent):
    chooser = Gtk.FileChooserDialog(title="Importar roteiro", transient_for=parent, action=Gtk.FileChooserAction.OPEN)
    chooser.add_button("Cancelar", Gtk.ResponseType.CANCEL)
    chooser.add_button("Abrir", Gtk.ResponseType.ACCEPT)
    markdown = Gtk.FileFilter()
    markdown.set_name("Markdown (*.md)")
    markdown.add_pattern("*.[mM][dD]")
    chooser.add_filter(markdown)
    try:
        filename = chooser.get_filename() if show(chooser) else None
    finally:
        chooser.destroy()
    if not filename:
        return None
    steps = qa.checklist(Path(filename).read_text(encoding="utf-8-sig"))
    if not steps:
        raise ValueError("O arquivo precisa ter passos numerados na seção Homologação do usuário.")
    preview, panel = form(parent, "Prévia do roteiro", "Adicionar passos")
    text = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
    text.get_buffer().set_text("\n\n".join(f"{item['number']}. {item['text']}" for item in steps))
    scroll = Gtk.ScrolledWindow(min_content_height=180)
    scroll.add(text)
    panel.pack_start(scroll, True, True, 0)
    try:
        return steps if show(preview) else None
    finally:
        preview.destroy()


def link_print(parent, session, step):
    if not session.prints:
        raise ValueError("A sessão ainda não tem prints.")
    dialog, panel = form(parent, "Vincular print ao passo")
    choices = Gtk.ComboBoxText()
    for evidence in session.prints:
        file = evidence["file"]
        linked = session.print_steps.get(file, evidence.get("step"))
        marker = " · já vinculado" if linked == step else ""
        choices.append(file, f"{Path(file).name} · bloco {evidence['id']:03d} · {report.timecode(evidence['offset'])}{marker}")
    choices.set_active(len(session.prints) - 1)
    panel.pack_start(choices, False, False, 0)
    try:
        return choices.get_active_id() if show(dialog) else None
    finally:
        dialog.destroy()


def review_finding(parent, session):
    if not session.findings:
        raise ValueError("Marque um achado durante a gravação para revisá-lo aqui.")
    dialog, panel = form(parent, "Revisar achados")
    choices = Gtk.ComboBoxText()
    for finding in session.findings.values():
        category = FINDING_CATEGORIES.get(finding.get("category"), "Achado")
        choices.append(str(finding["id"]), f"{category} {finding['id']:03d} · {report.event_time(session, finding)}")
    panel.pack_start(choices, False, False, 0)
    expected = field(panel, "Esperado")
    observed = field(panel, "Observado")
    panel.pack_start(Gtk.Label(label="Evidência confirmada", xalign=0), False, False, 0)
    prints = Gtk.ComboBoxText()
    panel.pack_start(prints, False, False, 0)
    suggestion = Gtk.Label(xalign=0, wrap=True)
    panel.pack_start(suggestion, False, False, 0)

    def select(_):
        finding = session.findings[int(choices.get_active_id())]
        expected.set_text(finding.get("expected", ""))
        observed.set_text(finding.get("observed", ""))
        prints.remove_all()
        prints.append("", "Sem print confirmado")
        nearest, best_delta = None, float("inf")
        for item in session.prints:
            if item["id"] != finding["block"]:
                continue
            delta = abs(item["offset"] - finding["offset"])
            file = item["file"]
            prints.append(file, f"{Path(file).name} · diferença de {delta:.1f} s")
            if delta < best_delta:
                nearest, best_delta = file, delta
        suggestion.set_text(f"Print sugerido · {Path(nearest).name} · diferença de {best_delta:.1f} s"
                            if nearest else "Este bloco não tem prints.")
        prints.set_active(0)
        if finding.get("print_file"):
            prints.set_active_id(finding["print_file"])

    choices.connect("changed", select)
    choices.set_active(len(session.findings) - 1)
    try:
        if show(dialog):
            return dict(id=int(choices.get_active_id()), expected=expected.get_text().strip(),
                        observed=observed.get_text().strip(), print_file=prints.get_active_id() or None)
    finally:
        dialog.destroy()


def review_terms(parent, session):
    dialog, panel = form(parent, "Revisar termos da transcrição", "Confirmar trecho")
    dialog.add_button("Salvar variantes", Gtk.ResponseType.APPLY)
    undo = dialog.add_button("Desfazer ajuste", Gtk.ResponseType.REJECT)
    confirm = dialog.get_widget_for_response(Gtk.ResponseType.ACCEPT)
    panel.pack_start(Gtk.Label(label="Uma variante por linha · ouvido => correto", xalign=0), False, False, 0)
    editor = Gtk.TextView()
    editor.get_buffer().set_text("\n".join(
        f"{key} => {value}" for key, value in session.metadata.get("vocabulary_aliases", {}).items()
    ))
    scroll = Gtk.ScrolledWindow(min_content_height=75)
    scroll.add(editor)
    panel.pack_start(scroll, False, False, 0)
    choices = Gtk.ComboBoxText()
    panel.pack_start(choices, False, False, 0)
    detail = Gtk.Label(xalign=0, wrap=True, max_width_chars=60, selectable=True)
    panel.pack_start(detail, False, False, 0)
    options = []

    def select(_):
        index = choices.get_active()
        if index < 0:
            undo.set_sensitive(False)
            confirm.set_sensitive(False)
            detail.set_text("Nenhuma sugestão pendente. Salve as variantes para atualizar a lista.")
            return
        block, segment, start, end, replacement, applied = options[index]
        confirm.set_sensitive(not applied)
        undo.set_sensitive(applied)
        original = segment["text"]
        if applied:
            edited = qa.reviewed_text(segment, session.corrections.get(block, {}))
            detail.set_text(f"Original · {original}\nConfirmado · {edited}")
        else:
            proposed = original[:start] + replacement + original[end:]
            detail.set_text(f"Original · {original}\nProposta · {proposed}")

    def populate():
        options.clear()
        choices.remove_all()
        replacements = session.metadata.get("vocabulary_aliases", {})
        for block in session.blocks:
            path = report.transcript_path(session, block)
            if not path.is_file():
                continue
            for segment in read_json(path):
                edits = session.corrections.get(block["id"], {})
                prefix = segment["start"], segment["end"], segment["text"]
                for key, replacement in edits.items():
                    if key[:3] == prefix:
                        options.append((block["id"], segment, key[3], key[4], replacement, True))
                        choices.append_text(
                            f"Bloco {block['id']:03d} · {report.timecode(segment['start'])} · "
                            f"{replacement} confirmado"
                        )
                for start, end, replacement in qa.suggestions(segment["text"], replacements):
                    if any(key[:3] == prefix and key[3] < end and key[4] > start for key in edits):
                        continue
                    options.append((block["id"], segment, start, end, replacement, False))
                    choices.append_text(
                        f"Bloco {block['id']:03d} · {report.timecode(segment['start'])} · "
                        f"{segment['text'][start:end]} → {replacement}"
                    )
        choices.set_active(0)
        select(choices)

    choices.connect("changed", select)
    try:
        populate()
        dialog.show_all()
        while True:
            response = dialog.run()
            if response == Gtk.ResponseType.APPLY:
                buffer = editor.get_buffer()
                try:
                    replacements = qa.aliases(buffer.get_text(*buffer.get_bounds(), False))
                except ValueError as error:
                    detail.set_text(str(error))
                    continue
                session.save_metadata(vocabulary_aliases=replacements)
            elif response in (Gtk.ResponseType.ACCEPT, Gtk.ResponseType.REJECT) and choices.get_active() >= 0:
                block, segment, start, end, replacement, _ = options[choices.get_active()]
                session.note("transcript_correction", id=block, segment_start=segment["start"],
                             segment_end=segment["end"], text=segment["text"], start=start, end=end,
                             replacement=replacement if response == Gtk.ResponseType.ACCEPT else None)
                report.export(session)
            else:
                return
            populate()
    finally:
        dialog.destroy()
