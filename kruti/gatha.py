"""Gatha Lines: split a book's classed lines (kruti/gatha_lines.py) into Kruti and gathas.

A Kruti starts at a heading, or where verse numbers restart at 1 without a part heading
(ढाल, दुहा, कलश) before them. Explanations printed between gathas are skipped and the
Kruti goes on; only a long run of prose with no gatha continuing the numbering after it,
or an index page, ends it. Tune, metre and refrain-marker lines never belong to a gatha.

Each gatha's first and last line are copied from the lines as read:
  numbered  - a gatha ends at its verse mark (॥3॥); a line holding several marks is cut
              at each one, so every gatha gets its own piece of it;
  no number - the layout decides: an empty gap or the indent of a gatha's first line;
              failing that, a steady count of lines per gatha confirmed by the line
              endings (॥ ; ।). Without either the block is not split.
"""
import re
import statistics
from dataclasses import dataclass, field

NUMBERED, INFERRED = "Numbered verse", "Number inferred (OCR garbled)"
BY_GAP, BY_COUNT = "No number - gap", "No number - line count"

_SONG_SERIAL = re.compile(r"^\W*\d{1,4}\s*[.)]")      # "१४. सुन ज्ञानी …": a song opens here
MAX_REFRAIN_LINES = 1        # lines of a refrain before the one with its marker (टेर): with
                             # more, a gatha whose number OCR lost may be among them

C_NO_HEADING, C_LOW_OCR, C_INFERRED = "no heading", "low OCR", "inferred break"
C_ONE_GATHA, C_JOINED = "one-gatha group", "one-gatha group joined"
C_ONE_LINE, C_LONG, C_PAGES, C_PROSE = "one-line gatha", "long gatha", "crosses pages", "next to prose"


@dataclass
class Gatha:
    part: str
    no: str                  # printed number, or "(n)" when the book prints none
    first: str
    last: str
    pages: tuple             # (first page, last page)
    how: str
    conf: float
    source: str              # "Text layer" / "OCR" / "Text layer + OCR"
    checks: list = field(default_factory=list)
    lines: int = 1           # printed lines (pieces) in the gatha
    full: str = ""           # every printed line of the gatha, one per line
    part_no: int = 0         # which part of the Kruti it is in (two parts may share a label)


@dataclass
class Span:
    """One row of the Excel: a part (ढाल) of a Kruti, or the whole Kruti when it has none."""
    part: str
    first_no: str
    last_no: str
    total: int               # gathas in the span
    first: str               # the whole first gatha, with a refrain printed before it
    last: str                # the whole last gatha
    pages: tuple             # (page the first gatha starts on, page the last one ends on)
    how: str
    conf: float
    source: str
    checks: list = field(default_factory=list)


@dataclass
class GKruti:
    no: int
    title: str
    gathas: list
    checks: list = field(default_factory=list)


@dataclass
class _Piece:
    line: object             # TLine
    text: str
    number: object = None    # verse number at its end (None = garbled mark)
    marked: bool = False     # ends at a verse mark
    refrain: bool = False    # last line of a refrain (… ।।टेर।।): ends no gatha
    loose: bool = False      # a refrain after a gatha: left out, unless a new Kruti starts with it
    tail: str = ""           # refrain cue printed after the number ("मो.")
    alt: str = ""            # second reading of the whole line, cue included


@dataclass
class _Unit:
    title: str = ""
    items: list = field(default_factory=list)   # _Piece, ("part", label) or ("prose",)
    prose_before: bool = False     # running prose right before its first gatha
    prose_after: bool = False      # … and right after its last one
    commentary: bool = False       # its prose includes explanation openers (अर्थ--)


_HOW_RANK = (NUMBERED, INFERRED, BY_GAP, BY_COUNT)


def spans(k: GKruti) -> list:
    """The first and last gatha of each part of a Kruti, as the customer marks them."""
    groups = []
    for g in k.gathas:
        if groups and groups[-1][-1].part_no == g.part_no:
            groups[-1].append(g)
        else:
            groups.append([g])
    joined = set()
    i = 1
    while i < len(groups):              # a label above every gatha (ढाल 1, ढाल 2 …): one group
        a, b = groups[i - 1], groups[i]
        if (len(b) == 1 and (len(a) == 1 or id(a) in joined) and a[0].part == b[0].part
                and b[0].no.isdigit() and a[-1].no.isdigit() and int(b[0].no) == int(a[-1].no) + 1):
            groups[i - 1:i + 1] = [a + b]
            joined.discard(id(a))
            joined.add(id(groups[i - 1]))
            continue
        i += 1
    i = 0
    while len(groups) > 1 and i < len(groups):      # a group of one gatha is rare: without a
        if len(groups[i]) == 1 and not groups[i][0].part:        # heading it is a wrong split
            j = i - 1 if i else 1
            whole = groups[j] + groups[i] if i else groups[i] + groups[j]
            groups[min(i, j):max(i, j) + 1] = [whole]
            joined.add(id(whole))
            i = max(0, i - 1)
            continue
        i += 1
    many = len(groups) > 1
    out = []
    for gs in groups:
        a, b = gs[0], gs[-1]
        checks = list(dict.fromkeys(a.checks + b.checks))
        if id(gs) in joined:
            checks.append(C_JOINED)
        elif many and len(gs) == 1:
            checks.append(C_ONE_GATHA)
        source = a.source if a.source == b.source else "Text layer + OCR"
        out.append(Span(a.part or b.part, a.no, b.no, len(gs), a.full or f"{a.first}\n{a.last}",
                        b.full or f"{b.first}\n{b.last}", (a.pages[0], b.pages[1]),
                        max(a.how, b.how, key=_HOW_RANK.index), min(a.conf, b.conf), source, checks))
    return out


def confidence(g, low_ocr: float) -> str:
    if g.how == BY_COUNT or g.conf < low_ocr or len(g.checks) >= 2:
        return "Low"
    if g.how != NUMBERED or g.checks:
        return "Medium"
    return "High"


# ---------------------------------------------------------------- phase A: Kruti units
def _closing_word(before, text: str) -> bool:
    """"॥ ५ ॥ इति ॥", "॥ ६ ॥ इति पदम् ॥": the work's closing words after its last number.
    A gatha can start with इति too ("इति भीति ने रोग शोक, …"): it has a comma, or is longer."""
    from .gatha_lines import mark_text
    words = mark_text(text).strip(" ।॥|").split()
    return (before.number is not None and bool(words) and words[0].strip("।॥|") == "इति"
            and len(words) <= 6 and not re.search(r"[,;]", text))


def _pieces(t) -> list:
    """A verse line cut at its verse marks. A line ending in a refrain cue (… મનડુ'૦)
    whose number was lost still ends its gatha."""
    from .gatha_lines import _REFRAIN_CUE, _core, ends_with_refrain_marker
    if not t.marks and ends_with_refrain_marker(t.text):
        return [_Piece(t, t.text.strip(), refrain=True, alt=t.alt)]
    core = _core(t.light)
    cue = _REFRAIN_CUE.search(core)
    before = core[:cue.start()].rstrip() if cue else ""
    ends = bool(cue) and not t.exact and not before.endswith((",", ";"))     # "…सिरदार; ऐसें०" is a half-line
    marks = t.marks or ([(len(t.text), None)] if ends else [])
    from .gatha_lines import _is_cue_line, light_normalize
    out, start = [], 0
    for end, number in marks:
        piece = t.text[start:end].strip()
        if piece and number is None and out and (
                _is_cue_line(light_normalize(piece)) or _closing_word(out[-1], piece)):
            out[-1].tail = f"{out[-1].tail} {piece}".strip()
            start = end                    # "॥१ ॥जगमे . ।": the refrain cue after the number
            continue
        if piece:                          # a mark alone ("४।।") still closes its gatha
            out.append(_Piece(t, piece, number, True))
        start = end
    rest = t.text[start:].lstrip(" ।॥|").strip()
    if rest and any(c.isalpha() for c in rest):
        if out and (_is_cue_line(light_normalize(rest)) or _closing_word(out[-1], rest)
                    or out[-1].number is not None and re.fullmatch(r"\([^()]*\)[\s.।॥]*", rest)):
            out[-1].tail = f"{out[-1].tail} {rest}".strip()
        else:
            out.append(_Piece(t, rest))
    if len(out) == 1:                      # a line shared by two gathas cannot be cut in alt
        out[0].alt = t.alt
    return out


def _units(lines, cfg) -> list:
    from .gatha_lines import explanation_opener, is_refrain_label, mark_text, names_kruti
    from .normalize import key_only
    opener = explanation_opener(cfg)
    units, cur = [], _Unit()
    title_open = False                     # consecutive heading lines make one title
    last_no, part_since, part_label = 0, False, ""
    prose_from = None                      # page where the current prose run started
    pending_start = 0                      # index in cur.items where the open gatha began
    prose_since_mark = False
    prose_lines, run_opener = 0, False        # the prose run just before this line

    def close():
        nonlocal cur, last_no, part_since, part_label
        if any(isinstance(x, _Piece) for x in cur.items):
            cur.prose_after = cur.items[-1] == ("prose",)
            units.append(cur)
        cur, last_no, part_since, part_label = _Unit(), 0, False, ""

    verse_lines = [t for t in lines if t.kind == "verse"]
    upcoming = {id(t): i for i, t in enumerate(verse_lines)}

    def next_numbers(t, k=3):
        i = upcoming[id(t)]
        nums = []
        for u in verse_lines[i:]:
            nums += [n for _, n in u.marks]
            if len(nums) >= k:
                break
        return nums

    def counts_on(i):
        """Do the numbers after line i go on from the last one? Two readable numbers
        must say so: one alone may be a misread 1."""
        if last_no < 2:
            return False
        nums = []
        for u in lines[i + 1:]:
            if nums and u.kind in ("heading", "part", "tune", "list"):
                break
            if u.kind == "verse":
                nums += [n for _, n in u.marks]
            if len(nums) >= 4:
                break
        return sum(n == last_no + 1 + j for j, n in enumerate(nums)) >= 2

    def new_group(label):
        nonlocal pending_start, part_label, part_since
        cur.items.append(("part", label))
        pending_start, part_label, part_since = len(cur.items), "", False

    title_keys = [key_only(w) for w in cfg["title_keywords"] if key_only(w)]
    for i, t in enumerate(lines):
        if t.kind == "heading" and not title_open and pending_start == len(cur.items) and not (
                names_kruti(t.light, title_keys)) and counts_on(i):
            new_group((t.alt or t.text).strip())        # a sub-heading: the numbers go on
            prose_from = None
            continue
        if t.kind == "heading":
            if title_open:
                cur.title = f"{cur.title} {(t.alt or t.text).strip()}".strip()
            else:
                close()
                cur.title = (t.alt or t.text).strip()
                title_open = True
                cur.prose_before = False
            prose_from = None
            continue
        if t.kind == "list":
            close()
            title_open = False
            continue
        if t.kind == "part":
            part_label = (t.alt or t.text).strip(" ।॥|:-")
            cur.items.append(("part", part_label))
            part_since, title_open, last_no = True, False, 0
            pending_start = len(cur.items)
            continue
        if t.kind == "prose":
            prose_since_mark = True
            prose_lines += 1
            if opener.match(t.light) or t.gloss:
                cur.commentary = True
                run_opener = True
            if not any(isinstance(x, _Piece) for x in cur.items):
                cur.prose_before = True
            if prose_from is None:
                prose_from = t.page
                if any(isinstance(x, _Piece) for x in cur.items):
                    cur.items.append(("prose",))
            title_open = False
            continue
        last_line = next((x.line for x in reversed(cur.items) if isinstance(x, _Piece)), None)
        ended = pending_start == len(cur.items) or bool(
            last_line and re.search(r"[.।॥]\s*(?:\S{1,5}\s*){0,2}$", last_line.text))
        if t.kind == "tune" and is_refrain_label(t.light, cfg):
            continue                    # "आंकणी" above a refrain, inside the Kruti
        if t.kind == "tune" and not title_open and ended and any(
                isinstance(x, _Piece) for x in cur.items) and cur.items[-1] != ("prose",) and not (
                isinstance(cur.items[-1], tuple) and cur.items[-1][0] == "part"):
            if counts_on(i):
                new_group((t.alt or t.text).strip())    # … unless the numbers go on
                continue
            close()                     # a tune line after a finished gatha: the next Kruti,
            pending_start = 0           # printed without a title
            continue
        if t.kind != "verse":
            continue                                   # tune, note, furniture
        title_open = False
        if prose_from is not None and prose_lines >= 2 and not run_opener and not cur.commentary:
            close()                     # running prose with no अर्थ/भावार्थ: not a commentary
            cur.prose_before = True
            pending_start = 0
        if prose_from is not None:
            nums = [n for n in next_numbers(t) if n is not None]
            continues = bool(nums) and last_no and nums[0] in (last_no + 1, last_no + 2)
            if t.page - prose_from > cfg["max_explanation_pages"] and not continues:
                close()
                pending_start = 0
            prose_from = None
        prose_lines, run_opener = 0, False
        for p in _pieces(t):
            if p.marked and p.number is not None and p.number == last_no and prose_since_mark:
                # "… ए भाव ॥ ११ ॥": an explanation closing with the gatha's number
                cut = max((i for i, x in enumerate(cur.items) if x == ("prose",)), default=None)
                if cut is not None and cut >= pending_start:
                    cur.items = cur.items[:cut + 1]
                continue
            if p.marked and p.number == 1 and last_no >= 2 and not part_since:
                after = [n for n in next_numbers(t, 4) if n is not None]
                after = after[after.index(1) + 1:] if 1 in after else after
                if part_label:
                    # inside a named part (દોહા): its next part, whose heading OCR lost
                    cur.items.insert(pending_start, ("part", ""))
                    part_label = ""
                elif not after or after[0] in (2, None) or after[0] != last_no + 2:
                    # verses restart at 1: a new Kruti begins with the open gatha
                    carried = [x for x in cur.items[pending_start:] if isinstance(x, _Piece)]
                    for x in carried:
                        x.loose = False
                    cur.items = cur.items[:pending_start]
                    close()
                    cur.items.extend(carried)
            if p.refrain:
                open_ = [x for x in cur.items[pending_start:] if isinstance(x, _Piece)]
                done = next((x for x in reversed(cur.items[:pending_start])
                             if isinstance(x, _Piece) or x[0] == "part"), None)
                opens_song = _SONG_SERIAL.match(mark_text((open_ + [p])[0].text))
                if isinstance(done, _Piece) and len(open_) <= MAX_REFRAIN_LINES and not opens_song:
                    # after a gatha: the refrain is no gatha, nor part of the next one -
                    # unless the next number is 1: then it opens the next Kruti
                    for x in open_ + [p]:
                        x.loose = True
            cur.items.append(p)
            if p.marked:
                if p.number is not None:
                    last_no = p.number
                elif last_no:
                    last_no += 1
                part_since = part_since and p.number is None
                pending_start = len(cur.items)
                prose_since_mark = False
    close()
    return units


# ---------------------------------------------------------------- phase B: gathas
def _continues(raw: list, last: int) -> bool:
    """Does this part count on from the part before (11, then 12 13 …) rather than
    restart at 1? Decided by which of the two its readable numbers agree with."""
    def hits(base):
        return sum(n == base + i for i, n in enumerate(raw, 1))
    if 1 in raw[:2]:
        return False                # printed from 1; lost numbers may put later ones in step
    return last > 0 and hits(last) >= 2 and hits(last) > hits(0)


def _fix_numbers(raw: list, last: int = 0) -> list:
    """[(number, inferred)] for the raw verse numbers of one part; `last` is the last
    number of the part before it."""
    out, prev = [], last if _continues(raw, last) else 0
    for i, n in enumerate(raw):
        expected = prev + 1
        nxt = next((x for x in raw[i + 1:] if x is not None), None)
        if n is None:
            out.append((expected, True))
        elif n == expected:
            out.append((n, False))
        elif prev == 0:                       # a part's first number: 1, unless the book
            misread = nxt is not None and (nxt <= 3 and n > nxt or nxt == n)   # starts later
            out.append((max(1, nxt - 1) if nxt != n else 1, True) if misread else (n, False))
        elif nxt is not None and nxt == expected + 1 or n > expected + 3 or n < expected:
            out.append((expected, True))
        else:
            out.append((n, False))
        prev = out[-1][0]
    return out


def _numbered(items, cfg):
    """[(part, [pieces], number_str, how, after_prose, unmarked, part_no)]"""
    items = [x for x in items if isinstance(x, tuple) or not x.loose]
    out, part, open_, prose = [], "", [], False
    groups = []                                   # per part: [(pieces, raw number, prose)]
    cur = []
    for x in items:
        if isinstance(x, tuple):
            if x[0] == "part":
                if open_:
                    cur.append((open_, None, prose, False))
                    open_ = []
                groups.append((part, cur))
                part, cur = x[1], []
            else:
                prose = True
            continue
        open_.append(x)
        if x.marked:
            cur.append((open_, x.number, prose, True))
            open_, prose = [], False
    from .gatha_lines import verse_like
    title = len(open_) == 1 and not verse_like(open_[0].line) and sum(
        n is not None for _, n, _, _ in cur) >= 2       # the next section's title, no gatha
    if open_ and not title:
        cur.append((open_, None, prose, False))
    groups.append((part, cur))
    last = 0
    for part_no, (part, gs) in enumerate(groups):
        fixed = _fix_numbers([n for _, n, _, _ in gs], last)
        last = fixed[-1][0] if fixed else last
        for (pieces, raw, prose, marked), (n, inferred) in zip(gs, fixed):
            how = INFERRED if inferred else NUMBERED
            out.append((part, pieces, str(n), how, prose, not marked, part_no))
    return out


def _weight(text: str) -> float:
    s = text.rstrip()
    return 1.0 if s.endswith("॥") else 0.75 if s.endswith(".") else 0.5 if s.endswith((";", "।")) else 0.0


def _last_word(text: str) -> str:
    from .normalize import key_only
    words = re.sub(r"[\W\d_]+$", "", text.strip()).split()
    return key_only(words[-1]) if words else ""


def _refrain_word_ends(pieces):
    """Cut points after each piece ending in the block's refrain word ("સ્વા." on line after
    line), or None. The word is short (an abbreviated refrain), closes at least 3 pieces and
    40% of them, and closes the last piece too."""
    from rapidfuzz import fuzz
    lasts = [_last_word(p.text) for p in pieces]
    counts = {}
    for w in lasts:
        if 2 <= len(w) <= 5:
            counts[w] = counts.get(w, 0) + 1
    if not counts:
        return None
    word = max(counts, key=counts.get)
    hits = [i for i, w in enumerate(lasts) if w and fuzz.ratio(w, word) >= 70]
    if len(hits) < 3 or len(hits) < 0.4 * len(pieces) or hits[-1] != len(pieces) - 1:
        return None
    return [i + 1 for i in hits[:-1]]


def _split_unnumbered(pieces, cfg):
    """[(pieces)] and how, or (None, None) when no layout or ending pattern agrees."""
    n, max_len = len(pieces), cfg["long_gatha_lines"]

    def cut(starts):
        starts = sorted(set([0] + starts))
        parts = [pieces[a:b] for a, b in zip(starts, starts[1:] + [n])]
        return parts if len(parts) >= 2 and max(len(p) for p in parts) <= max_len else None

    from .gatha_lines import REFRAIN_AFTER_DOTS
    ends = [i + 1 for i in range(n - 1) if REFRAIN_AFTER_DOTS.search(pieces[i].line.light)]
    if len(ends) >= 1 and REFRAIN_AFTER_DOTS.search(pieces[-1].line.light) and (parts := cut(ends)):
        return parts, BY_GAP                     # each stanza closes with its refrain cue
    ends = _refrain_word_ends(pieces)
    if ends is not None and (parts := cut(ends)):
        return parts, BY_GAP                     # "… સાથરે, સ્વા.": a repeated refrain word
    gaps = [i for i in range(1, n) if pieces[i].line.gap_above >= cfg["gatha_gap"]]
    if gaps and (parts := cut(gaps)):
        return parts, BY_GAP
    a = pieces[0].line.indent
    ind = [i for i in range(1, n) if abs(pieces[i].line.indent - a) < 0.04
           and abs(pieces[i - 1].line.indent - a) >= 0.04]
    if ind and (parts := cut(ind)):
        return parts, BY_GAP
    best = None
    for k in (2, 4, 3):
        if n < 2 * k:
            continue
        at = [_weight(pieces[i].text) for i in range(k - 1, n, k)]
        other = [_weight(pieces[i].text) for i in range(n) if (i + 1) % k]
        score = sum(at) / len(at) - (sum(other) / len(other) if other else 0)
        if score >= 0.5 and (best is None or score > best[0]):
            best = (score, k)
    if not best:                        # couplets: half-lines end in , or ; gatha ends do not
        for k in (2, 4):
            if n < 2 * k or n % k:
                continue
            half = [pieces[i].text.rstrip()[-1:] in ",;" for i in range(n) if (i + 1) % k]
            ends = [pieces[i].text.rstrip()[-1:] not in ",;" for i in range(k - 1, n, k)]
            if sum(half) >= 0.7 * len(half) and sum(ends) >= 0.7 * len(ends):
                best = (0, k)
                break
    if best:
        k = best[1]
        return [pieces[i:i + k] for i in range(0, n, k)], BY_COUNT
    return None, None


def _source(pieces) -> str:
    kinds = {p.line.source for p in pieces}
    if kinds == {"text"}:
        return "Text layer"
    return "OCR" if kinds == {"ocr"} else "Text layer + OCR"


def _gatha(part, no, pieces, how, cfg, extra=(), part_no=0) -> Gatha:
    first = pieces[0].text
    last = pieces[-1].text
    bare = re.sub(r"[।॥|.\s\d०-९૦-૯]", "", re.sub(r"\S*[0०૦](?=[\s.।॥)]|$)", "", last))
    letters = sum(c.isalpha() for c in bare)
    if len(pieces) > 1 and (letters < 3 or not re.search(r"[^\W\d_]", bare)):
        last = f"{pieces[-2].text} {last}"          # a verse mark (and cue) alone on its line
    confs = [p.line.conf for p in pieces]
    pages = (pieces[0].line.page, pieces[-1].line.page)
    g = Gatha(part, no, first, last, pages, how, round(sum(confs) / len(confs), 1),
              _source(pieces), list(extra), len(pieces), _full_text(pieces), part_no)
    if g.conf < cfg["low_ocr_confidence"]:
        g.checks.append(C_LOW_OCR)
    if how != NUMBERED:
        g.checks.append(C_INFERRED)
    if len(pieces) > cfg["long_gatha_lines"]:
        g.checks.append(C_LONG)
    if pages[0] != pages[1]:
        g.checks.append(C_PAGES)
    return g


def _full_text(pieces) -> str:
    """All the gatha's lines, in the second reading where there is one; a verse mark alone on its line joins the line before it."""
    out = []
    for p in pieces:
        text = p.alt.strip() or f"{p.text} {p.tail}".strip()
        if out and not any(c.isalpha() for c in p.text):
            out[-1] = f"{out[-1]} {text}"
        else:
            out.append(text)
    return "\n".join(out)


def _none_missing(rows, i) -> bool:
    """Readable numbers (or the start of a part that counts on from the one before) on
    both sides of gatha i, and in step with the gathas between
    them, prove that no number was lost there: its extra lines are its own."""
    def anchor(step):
        j = i + step
        while 0 <= j < len(rows) and rows[j][6] == rows[i][6]:
            if rows[j][3] == NUMBERED:
                return j
            j += step
        return None
    a, b = anchor(-1), anchor(1)
    if b is None:
        return False
    if a is None:
        a = next(j for j, r in enumerate(rows) if r[6] == rows[i][6])
        if a == 0 or int(rows[a][2]) != int(rows[a - 1][2]) + 1:
            return False                # restarts at 1: an inferred 1 proves nothing
    return a < i and int(rows[b][2]) - int(rows[a][2]) == b - a


def _unit_gathas(unit, cfg) -> list:
    pieces = [x for x in unit.items if isinstance(x, _Piece)]
    out = []
    if sum(p.marked for p in pieces) >= 2:
        rows = _numbered(unit.items, cfg)
        sizes = sorted(len(ps) for _, ps, _, how, _, _, _ in rows if how == NUMBERED)
        usual = sizes[len(sizes) // 2] if len(sizes) >= 3 else 0
        for i, (part, ps, no, how, prose, unmarked, part_no) in enumerate(rows):
            extra = [C_PROSE] if prose else []
            if not ps:
                continue
            k = len(ps) // usual if usual else 1
            if (usual and k >= 2 and len(ps) == k * usual and no.isdigit()
                    and not (how == NUMBERED and int(no) < k)     # nothing is missing before a 1
                    and not _none_missing(rows, i)
                    and not any(p.refrain for p in ps)):      # a refrain + gatha 1 is one gatha
                # a lost verse number joined k gathas of the usual size: split them again
                for j in range(k):
                    out.append(_gatha(part, str(max(int(no) - k, 0) + 1 + j),
                                      ps[j * usual:(j + 1) * usual],
                                      how if j == k - 1 else INFERRED, cfg, extra if j == 0 else [],
                                      part_no))
                continue
            out.append(_gatha(part, no, ps, how, cfg, extra, part_no))
    else:
        part, part_no, run, prose_before, blocks = "", 0, [], False, []
        for x in unit.items + [("end",)]:
            if isinstance(x, _Piece):
                run.append(x)
                continue
            if run:
                blocks.append((part, part_no, run, prose_before))
                run, prose_before = [], False
            if x[0] == "part":
                part, part_no = x[1], part_no + 1
            elif x[0] == "prose":
                prose_before = True
        from .gatha_lines import verse_like
        for part, part_no, run, prose in blocks:
            if sum(verse_like(x.line) for x in run) < cfg["min_verse_like"] * len(run):
                continue                # a title page, an address: lines that end like no verse
            parts, how = _split_unnumbered(run, cfg)
            for i, ps in enumerate(parts or [], 1):
                out.append(_gatha(part, f"({i})", ps, how, cfg, [C_PROSE] if prose and i == 1 else [],
                                  part_no))
    return out


def _drop_stray_marks(lines) -> None:
    """A number far out of sequence, right before the expected one (… માંસ, ३० then
    … ॥7॥): a refrain cue such as રૂ૦ read as digits, not a verse mark."""
    marks = [(t, k) for t in lines if t.kind == "verse" for k in range(len(t.marks))]
    nums = [t.marks[k][1] for t, k in marks]
    drop, prev = set(), None
    # the same number again and again (३० on every first half-line): a cue, not a verse
    counts, fits, before = {}, set(), None
    for n in nums:
        if n is not None and before is not None:
            if n == before + 1:
                fits.add(n)                            # continues the numbering somewhere
            elif n not in (1, before + 2):
                counts[n] = counts.get(n, 0) + 1       # out of sequence here
        before = n if n is not None else before
    suspect = {n for n, c in counts.items() if n >= 10 and c >= 3 and n not in fits}
    last = None
    for i, n in enumerate(nums):
        if n in suspect and (last is None or n != last + 1):
            drop.add(i)
        elif n is not None:
            last = n
    for i, n in enumerate(nums):
        if n is None or i in drop:
            continue
        nxt = next((x for j, x in enumerate(nums[i + 1:], i + 1) if x is not None and j not in drop),
                   None)
        if (prev is not None and n > prev + 2       # far ahead; a misread lower number
                and nxt is not None and nxt in (prev + 1, prev + 2)):   # stays (inferred)
            around = [j for j in (i - 1, i + 1) if 0 <= j < len(nums) and j not in drop]
            t, k = marks[i]
            in_dandas = re.search(r"[।॥|]\s*[^\W_]{1,3}\s*[।॥|]+\s*$", t.text[:t.marks[k][0]])
            if in_dandas and nxt == prev + 2 and all(nums[j] in (prev, nxt) for j in around) and len(around) == 2:
                prev += 1               # 30, 37, 32: the one number missing here, misread
                continue
            drop.add(i)
            continue
        prev = n
    # "…लाल।।" closing every half-line: empty marks between two consecutive numbers (or
    # more of them than numbers are missing) are not verse marks
    section, count = {}, 0              # how many titles stand before each line
    for t in lines:
        count += t.kind == "heading"
        section[id(t)] = count
    known = [i for i, n in enumerate(nums) if n is not None and i not in drop]
    for a, b in zip([-1] + known, known):
        empties = [i for i in range(a + 1, b) if nums[i] is None and i not in drop]
        if not empties:
            continue
        lo = nums[a] if a >= 0 else 0
        missing = nums[b] - lo - 1 if nums[b] > lo else nums[b] - 1
        if nums[b] <= lo and a >= 0:
            here = section[id(marks[b][0])]
            new = [i for i in empties if section[id(marks[i][0])] == here]
            if section[id(marks[a][0])] != here:
                empties = new           # after the new title: only the new Kruti's own gathas
            else:
                missing += 1            # a restart: the old Kruti may still have one gatha
        excess = len(empties) - max(0, missing)
        if excess <= 0:
            continue

        def doubtful(i):
            """An empty danda pair ("लाल।।"), or a mark ending a half-line ("…તાસ; ર"),
            not a gatha end written with dots or a garbled digit after a full stop."""
            t, k = marks[i]
            before = t.text[:t.marks[k][0]].rstrip()
            core = re.sub(r"\s*\S{0,2}$", "", before).rstrip()   # without the garbled digit
            return before[-1:] in "।॥|" or core[-1:] in ",;"
        order = [i for i in empties if doubtful(i)]
        drop.update(order[:excess])
    # "…પંક્તિ..." then the short refrain line "મોહ રે ઉતારો મુનિરાજજી ૨": the number on
    # the refrain line ends the gatha, the dots before it do not
    verse = [t for t in lines if t.kind == "verse"]
    for t, nxt in zip(verse, verse[1:]):
        if (t.marks and t.marks[-1][1] is None and len(nxt.marks) == 1 and nxt.fill < 0.5
                and nxt.page == t.page):
            k = len(t.marks) - 1
            i = next((j for j, (tt, kk) in enumerate(marks) if tt is t and kk == k), None)
            if i is not None:
                drop.add(i)
    for i in sorted(drop, reverse=True):
        t, k = marks[i]
        t.marks = t.marks[:k] + t.marks[k + 1:]


def _clean_marks(lines) -> None:
    """Before numbers are compared: a refrain's "।।टेर।।" is no gatha end, and one garbled
    number read as two marks ("रे।।" + "[॥।", "प्रभु।।" + "।5॥") is one mark."""
    from .gatha_lines import ends_with_refrain_marker
    for t in lines:
        if t.kind != "verse" or not t.marks:
            continue
        if ends_with_refrain_marker(t.text) and all(n is None for _, n in t.marks):
            t.marks = []
            continue
        keep = []
        for end, number in t.marks:
            if keep and keep[-1][1] is None and not any(
                    c.isalpha() for c in t.text[keep[-1][0]:end]):
                keep.pop()
            keep.append((end, number))
        t.marks = keep


def _exact_marks(lines) -> None:
    """A text layer typeset with the book loses no verse numbers (one made by OCR can). Where it numbers the gathas, an empty "।।" is the
    end of a half-stanza, not of a gatha."""
    run = []

    def settle():
        if sum(n is not None for t in run for _, n in t.marks) >= 2:
            for t in run:
                t.marks = [(e, n) for e, n in t.marks if n is not None]
                t.exact = True
        run.clear()

    for t in lines:
        if t.kind in ("heading", "part", "list"):
            settle()
        elif t.kind == "verse" and t.source == "text" and not t.ocr_layer:
            run.append(t)
    settle()


def _second_opinion(lines) -> None:
    """A number that breaks the sequence, where the line's second reading has the one
    expected (39 read as ३१, 4 read as 5): take the second reading's - but only when the
    next number follows from it, or there is none: the second reading misreads too."""
    def next_number(i):
        for u in lines[i + 1:]:
            if u.kind == "heading":
                return None
            n = next((n for _, n in u.marks if n is not None), None) if u.kind == "verse" else None
            if n is not None:
                return n
        return None

    last = None
    for i, t in enumerate(lines):
        if t.kind == "heading":
            last = None
        if t.kind != "verse" or not t.marks:
            continue
        end, n = t.marks[-1]
        if (last is not None and len(t.marks) == 1 and n != last + 1
                and t.alt_no == last + 1 and next_number(i) in (None, 1, last + 2)):
            n = t.alt_no
            t.marks = [(end, n)]
        if n is not None:
            last = n
        elif last is not None:
            last += 1


def split_gathas(lines: list, cfg: dict) -> list:
    """GKruti with 2 or more gathas, in book order, numbered 1, 2, 3 …"""
    _clean_marks(lines)
    _exact_marks(lines)
    _second_opinion(lines)
    _drop_stray_marks(lines)
    krutis = []
    for unit in _units(lines, cfg):
        gathas = _unit_gathas(unit, cfg)
        if len(gathas) < 2:
            continue
        if (not unit.title and unit.prose_before and unit.prose_after and not unit.commentary
                and len(gathas) <= cfg["max_quote_gathas"]):
            continue                    # verses quoted inside a preface or biography
        checks = [] if unit.title else [C_NO_HEADING]
        if statistics.median(g.lines for g in gathas) >= 2:
            for g in gathas:
                if g.lines == 1:
                    g.checks.append(C_ONE_LINE)     # among multi-line gathas: a missed mark?
        for g in gathas:
            g.checks = checks + g.checks
        krutis.append(GKruti(len(krutis) + 1, unit.title, gathas, checks))
    return krutis

