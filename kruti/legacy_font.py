"""Gatha Lines: exact Unicode text from PDFs set in the old Walkman-Chanakya 90x fonts.

These fonts draw Devanagari with Latin character codes, so the PDF's text copies out as
"jsAA1AA" for रे।।1।।. Each code below was checked against its printed shape in B052034;
other old fonts (Kruti Dev, plain Chanakya) use different codes and are not decoded. A page
with a code that is not in the table is refused, and is read by OCR instead: no guessing.
"""
import re
import unicodedata

_FONT = re.compile(r"^(?:[A-Z]{6}\+)?Walkman-?Chanakya90\d", re.I)

# marks that are drawn out of reading order, as private characters until they are placed
_REPH, _I, _I_REPH, _I_ANU, _I_REPH_ANU = map(chr, range(0xE000, 0xE005))
_UU, _PHA, _PH, _KRA, _KTA = map(chr, range(0xE010, 0xE015))

_CODES = {
    # consonants; a half form followed by k (ा) is the full letter
    "d": "क", "D": "क्", "[": "ख्", "•": "ख", "x": "ग", "X": "ग्", "?": "घ्", "Ä": "ङ",
    "p": "च", "P": "च्", "N": "छ", "t": "ज", "T": "ज्", ">": "झ", "Ö": "झ्", "×": "ञ्",
    "V": "ट", "ê": "ट", "ð": "्ट", "B": "ठ", "M": "ड", "<": "ढ", ".": "ण्",
    "r": "त", "R": "त्", "F": "थ्", "n": "द", "/": "ध", "è": "ध्", "u": "न", "U": "न्",
    "i": "प", "I": "प्", "c": "ब", "C": "ब्", "H": "भ्", "e": "म", "E": "म्",
    ";": "य", "Õ": "य्", "Ô": "्य", "j": "र", "y": "ल", "Y": "ल्", "G": "ळ", "o": "व", "O": "व्",
    "'": "श्", "Ü": "श्", "\"": "ष्", "l": "स", "L": "स्", "g": "ह", "õ": "्ग", "ï": "्क",
    # conjuncts
    "{": "क्ष्", "=": "त्र्", "K": "ज्ञ", "J": "श्र", "|": "द्य", "}": "द्व", "¼": "द्ध", "í": "द्द",
    "Á": "द्म", "‰": "द्भ", "æ": "द्र", "Â": "न्न", "Ù": "त्त्", "Ø": "क्र", "ç": "प्र", "Ï": "स्र",
    "Š": "ल्ल", "È": "ह्ल", "É": "ह्न", "Ê": "ह्ण", "ß": "ह्र", "à": "ह्व", "á": "ह्य", "ã": "ह्म",
    "Ñ": "कृ", "â": "हृ", "#": "रु", ":": "रू", "z": "्र", "ª": "्र", "~": "्", "+": "़",
    # vowels and signs
    "v": "अ", "b": "इ", "m": "उ", ",": "ए", "½": "ऋ", "Í": "ऋ", _UU: "ऊ", _PHA: "फ", _PH: "फ्", _KRA: "क्र", _KTA: "क्त",
    "k": "ा", "h": "ी", "q": "ु", "˜": "ु", "w": "ू", "`": "ृ", "s": "े", "S": "ै",
    "a": "ं", "¡": "ँ", "%": "ः", "¿": "ऽ",
    "f": _I, "Z": _REPH, "±": _REPH + "ं", "£": _I_REPH, "¯": _I_ANU, "²": _I_REPH_ANU,
    # punctuation and digits
    "A": "।", "]": ",", "-": ".", "&": "-", "@": "/", "\\": "?", "_": ";", "^": "‘", "*": "’",
    "(": "(", ")": ")", "!": "!", "¹": "[", "º": "]", " ": " ",
    "û": "१", "ü": "२", "ý": "३", "þ": "४", "ÿ": "५", "ö": "६", "÷": "७", "ø": "८", "ù": "९", "ú": "०",
    **{d: d for d in "0123456789"},
}
_C = "[क-ह]़?"
_CLUSTER = f"(?:{_C}्)*{_C}"
_SIGN = "[ािीुूृेैोौ]"


def is_legacy_font(name: str) -> bool:
    return bool(_FONT.match(name))


def decode(raw: str):
    """Unicode text of a run of Walkman-Chanakya codes, or None if a code is unknown."""
    s = " ".join(raw.split())
    # Q is a hook on the letter before it, even with a sign between ("iwQ" फू, "=kaQ" क्रं)
    for letter, hooked in (("m", _UU), ("i", _PHA), ("=k", _KRA), ("Ùk", _KTA)):
        s = re.sub(f"{letter}([kqw`sSah¡]*)Q", rf"{hooked}\1", s)
    s = s.replace("IQ", _PH)
    if any(c not in _CODES for c in s):
        return None
    s = "".join(_CODES[c] for c in s)
    s = re.sub("्([ुूृंँ]?)ा", r"\1", s)                     # half letter + its stem
    s = re.sub(r"(^|\s)ः", r"\1:", s)                        # standing alone, a colon
    s = s.replace("इ" + _REPH, "ई")
    s = re.sub(f"्{_REPH}({_C})", rf"्\1{_REPH}", s)         # र् drawn inside its cluster …
    s = re.sub(f"{_REPH}({_SIGN})", rf"\1{_REPH}", s)        # … or before its vowel sign
    s = re.sub(f"{_I}({_CLUSTER})", r"\1ि", s)               # ि is drawn before its letters
    s = re.sub(f"{_I_ANU}({_CLUSTER})", r"\1िं", s)
    s = re.sub(f"{_I_REPH}({_CLUSTER})", rf"\1ि{_REPH}", s)
    s = re.sub(f"{_I_REPH_ANU}({_CLUSTER})", rf"\1ि{_REPH}ं", s)
    s = re.sub("([ंँ])(" + _SIGN + ")", r"\2\1", s)
    s = s.replace("ाे", "ो").replace("ाै", "ौ").replace("ेा", "ो").replace("ैा", "ौ")
    s = re.sub(f"({_CLUSTER}{_SIGN}*[ंँ]?){_REPH}", r"र्\1", s)     # र् is drawn after them
    for a, b in (("अो", "ओ"), ("अौ", "औ"), ("अा", "आ"), ("एे", "ऐ")):
        s = s.replace(a, b)
    if any(0xE000 <= ord(c) <= 0xE0FF for c in s):
        return None                                         # a mark with no letter to sit on
    return unicodedata.normalize("NFC", s)


def legacy_lines(d: dict):
    """Lines of a PyMuPDF page.get_text("dict") set in these fonts, or None when the page
    is mostly in another font or holds a code that is not known."""
    from .layout import Line
    legacy = other = 0
    lines = []
    for b, block in enumerate(d.get("blocks", [])):
        for ln in block.get("lines", []) if block.get("type", 0) == 0 else []:
            runs = []                                       # [is legacy, text]: a word may
            for s in ln.get("spans", []):                   # continue in the next span
                font, text = s.get("font", ""), s.get("text", "")
                if font.startswith("V6X_OCR"):
                    continue                                # a hidden OCR layer
                old = is_legacy_font(font)
                n = len("".join(text.split()))
                legacy, other = legacy + n * old, other + n * (not old)
                if runs and runs[-1][0] == old:
                    runs[-1][1] += text
                else:
                    runs.append([old, text])
            parts = [decode(t) if old else t for old, t in runs]
            if any(p is None for p in parts):
                return None
            text = " ".join(" ".join(parts).split())
            if text:
                lines.append(Line(text, *ln["bbox"], 100.0, b, 0))
    return lines if legacy and other <= 0.1 * legacy else None
