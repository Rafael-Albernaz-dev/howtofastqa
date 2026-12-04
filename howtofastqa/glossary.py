"""Read technical terms and normalize matching spans of transcribed text."""

import re
import unicodedata

WORD = re.compile(r"[^\W_]+(?:\+\+|#)?")
JOIN = re.compile(r"(?:[ \t_-]*|[./])")
LIST_MARKER = re.compile(r"^(?:[-*+]|\d+[.)])\s+")


def parse_glossary(markdown):
    terms = {}
    for raw_line in markdown.splitlines():
        line = raw_line.strip()
        if line.startswith(("# ", "```", "~~~")) or re.match(r"^#{2,6}(?:\s|$)", line):
            continue
        line = LIST_MARKER.sub("", line)
        for item in line.split(";"):
            term = item.strip()
            for marker in ("`", "**", "__"):
                if term.startswith(marker) and term.endswith(marker) and len(term) > 2 * len(marker):
                    term = term[len(marker):-len(marker)].strip()
            if term:
                terms.setdefault(term.casefold(), term)
    return list(terms.values())


def term_key(text):
    normalized = unicodedata.normalize("NFC", text).casefold()
    if any(char.isalpha() for char in normalized):
        normalized = re.sub(r"[ \t_-]+", "", normalized)
    return normalized


def format_terms(text, terms):
    spellings = {}
    for term in terms:
        if WORD.search(term):
            spellings.setdefault(term_key(term), term)
    if not spellings:
        return text

    max_length = max(map(len, spellings))
    words = list(WORD.finditer(text))
    pieces = []
    cursor = 0
    index = 0
    while index < len(words):
        start = words[index].start()
        match = None
        for last in range(index, len(words)):
            end = words[last].end()
            if last > index and not JOIN.fullmatch(text[words[last - 1].end():words[last].start()]):
                break
            candidate = term_key(text[start:end])
            if len(candidate) > max_length:
                break
            if candidate in spellings:
                match = last, end, spellings[candidate]
        if match is None:
            index += 1
            continue
        last, end, spelling = match
        pieces.extend((text[cursor:start], spelling))
        cursor = end
        index = last + 1
    pieces.append(text[cursor:])
    return "".join(pieces)
