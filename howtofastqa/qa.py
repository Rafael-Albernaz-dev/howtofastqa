"""Parse QA checklists and apply confirmed transcript edits."""

import re

SECTION = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)(?:\s+#+)?\s*$")
STEP = re.compile(r"^(\s*)(\d+)[.)]\s+(.+)$")
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")


def checklist(markdown):
    """Read the ordered list under the user-acceptance heading."""
    level = None
    indent = None
    items = []
    fence = None
    for line in markdown.splitlines():
        boundary = FENCE.match(line)
        if boundary:
            marker = boundary[1]
            if fence is None:
                fence = marker
            elif marker.startswith(fence) and not line[boundary.end():].strip():
                fence = None
            continue
        if fence:
            continue
        heading = SECTION.match(line)
        if heading:
            if level is not None:
                if len(heading[1]) <= level:
                    break
                continue
            if heading[2].strip().casefold() == "homologação do usuário":
                level = len(heading[1])
            continue
        if level is None:
            continue
        match = STEP.match(line)
        if match and (indent is None or len(match[1]) == indent):
            indent = len(match[1])
            items.append((int(match[2]), [match[3].strip()]))
        elif items and line.strip() and len(line) - len(line.lstrip()) > indent:
            items[-1][1].append(line.strip())
    return [{"number": number, "text": " ".join(parts)} for number, parts in items]


def aliases(text):
    replacements = {}
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        before, separator, after = line.partition("=>")
        before, after = before.strip(), after.strip()
        if not separator or not before or not after or before == after:
            raise ValueError(f"Linha {number} inválida. Use uma variante por linha no formato ouvido => correto.")
        replacements[before] = after
    return replacements


def suggestions(text, replacements):
    for original, replacement in replacements.items():
        pattern = re.compile(r"(?<!\w)" + re.escape(original) + r"(?!\w)", re.IGNORECASE)
        for match in pattern.finditer(text):
            if match.group() != replacement:
                yield match.start(), match.end(), replacement


def reviewed_text(segment, corrections):
    text = segment["text"]
    base = segment["start"], segment["end"], text
    edits = sorted(
        (key[3], key[4], replacement) for key, replacement in corrections.items()
        if key[:3] == base
    )
    pieces, cursor = [], 0
    for start, end, replacement in edits:
        if cursor <= start < end <= len(text):
            pieces.extend((text[cursor:start], replacement))
            cursor = end
    return "".join([*pieces, text[cursor:]])
