"""Gatha Lines: reading pages as positioned lines.   Run:  python -m pytest tests"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from kruti.layout import (Line, _read_cache, lines_from_tesseract,  # noqa: E402
                          lines_from_text_dict, order_lines)


def _tess(words):
    """words: (text, left, top, width, height, conf, block, par, line)"""
    keys = ("text", "left", "top", "width", "height", "conf", "block_num", "par_num", "line_num")
    return {k: [w[i] for w in words] for i, k in enumerate(keys)}


def test_tesseract_words_grouped_into_lines():
    data = _tess([("शांति", 100, 100, 80, 30, 90, 1, 1, 1),
                  ("जिनेसर", 200, 102, 100, 30, 80, 1, 1, 1),
                  ("", 0, 0, 0, 0, -1, 1, 1, 1),
                  ("सोलमा", 100, 160, 90, 30, 70, 1, 1, 2)])
    lines = lines_from_tesseract(data, scale=2.0)
    assert [ln.text for ln in lines] == ["शांति जिनेसर", "सोलमा"]
    first = lines[0]
    assert (first.x0, first.y0, first.x1, first.y1) == (50, 50, 150, 66)
    assert first.conf == 85
    assert (first.block, first.par) == (1, 1)


def test_text_dict_spans_joined_per_line():
    d = {"blocks": [{"type": 0, "lines": [
        {"bbox": (10, 20, 200, 35), "spans": [{"text": "ऋषभ "}, {"text": "जिनेसर"}]},
        {"bbox": (10, 40, 150, 55), "spans": [{"text": "प्रीतम"}]}]},
        {"type": 1}]}
    lines = lines_from_text_dict(d)
    assert [ln.text for ln in lines] == ["ऋषभ जिनेसर", "प्रीतम"]
    assert all(ln.conf == 100 for ln in lines)
    assert (lines[0].x0, lines[0].y1) == (10, 35)


def test_same_row_fragments_merged():
    a = Line("पहलो भाग,", 50, 100, 250, 120, 90)
    b = Line("बीजो भाग ॥1॥", 300, 102, 500, 121, 80)
    c = Line("आगली ओळ", 50, 140, 250, 160, 90)
    out = order_lines([b, c, a], width=600)
    assert [ln.text for ln in out] == ["पहलो भाग, बीजो भाग ॥1॥", "आगली ओळ"]
    assert (out[0].x0, out[0].x1, out[0].conf) == (50, 500, 85)


def test_two_columns_read_in_column_order():
    """Separate text blocks on each side of an empty gutter, and gathas ending (॥) in
    the left column: two columns, not the halves of each row."""
    left = [f"डावी {i}" + (" ॥" if i % 2 else ",") for i in range(4)]
    right = [f"जमणी {i}" + (" ॥" if i % 2 else ",") for i in range(4)]
    lines = []
    for i in range(4):
        y = 100 + 40 * i
        lines.append(Line(left[i], 50, y, 250, y + 20, 90, block=1))
        lines.append(Line(right[i], 360, y + 5, 560, y + 25, 90, block=2))
    out = order_lines(lines, width=600)
    assert [ln.text for ln in out] == left + right


def test_side_by_side_halves_are_rows():
    """Every row: "first half," on the left, "second half ॥n॥" on the right."""
    lines = []
    for i in range(4):
        y = 100 + 40 * i
        lines.append(Line(f"पहलो {i},", 50, y, 250, y + 20, 90, block=1))
        lines.append(Line(f"बीजो {i} ॥{i + 1}॥", 360, y, 560, y + 20, 90, block=2))
    out = order_lines(lines, width=600)
    assert [ln.text for ln in out] == [f"पहलो {i}, बीजो {i} ॥{i + 1}॥" for i in range(4)]


def test_full_width_line_keeps_single_column():
    lines = [Line("शीर्षक आखी पहोळाईमां छापेलुं छे", 50, 60, 560, 80, 90),
             Line("डावी", 50, 100, 250, 120, 90), Line("जमणी", 360, 140, 560, 160, 90)]
    out = order_lines(lines, width=600)
    assert [ln.text for ln in out] == ["शीर्षक आखी पहोळाईमां छापेलुं छे", "डावी", "जमणी"]


def test_cache_ignores_torn_last_line(tmp_path):
    p = tmp_path / "c.jsonl"
    rows = [{"page": n, "v": 4, "source": "text", "confidence": 100.0, "width": 600, "height": 800,
             "lines": [{"text": "क", "x0": 1, "y0": 2, "x1": 3, "y1": 4, "conf": 100,
                        "block": 0, "par": 0}]} for n in (1, 2)]
    p.write_text("\n".join(json.dumps(r) for r in rows) + '\n{"page": 3, "sou', encoding="utf-8")
    done = _read_cache(str(p), page_count=5)
    assert sorted(done) == [1, 2]
    assert done[1].lines[0].text == "क"


def test_read_layout_only_some_pages(tmp_path):
    import pymupdf
    from kruti.gatha_lines import gatha_config
    from kruti.layout import read_layout
    pdf = tmp_path / "b.pdf"
    doc = pymupdf.open()
    for i in range(5):
        doc.new_page().insert_text((72, 72), f"page {i + 1}")
    doc.save(pdf)
    cfg = gatha_config({"layout_cache_dir": str(tmp_path / "cache"), "min_indic_ratio": 0.0, "min_text_chars": 1})
    got = read_layout(str(pdf), cfg, only={2, 4})
    assert [p.page for p in got] == [2, 4]
    assert [ln.text for ln in got[0].lines] == ["page 2"]
    assert [p.page for p in read_layout(str(pdf), cfg)] == [1, 2, 3, 4, 5]


def test_failed_ocr_page_is_not_cached(tmp_path, monkeypatch):
    import pymupdf
    import pytesseract
    from kruti.gatha_lines import gatha_config
    from kruti.layout import read_layout
    pdf = tmp_path / "scan.pdf"
    doc = pymupdf.open()
    doc.new_page().draw_rect(pymupdf.Rect(50, 50, 200, 200))     # no text: goes to OCR
    doc.save(pdf)
    cfg = gatha_config({"layout_cache_dir": str(tmp_path / "cache"), "force_ocr": True})

    def broken(*a, **k):
        raise pytesseract.TesseractNotFoundError()
    monkeypatch.setattr(pytesseract, "image_to_data", broken)
    assert read_layout(str(pdf), cfg)[0].lines == []

    calls = []

    def works(*a, **k):
        calls.append(1)
        return {"text": ["नमो"], "conf": [90], "left": [10], "top": [10], "width": [50],
                "height": [20], "block_num": [1], "par_num": [1], "line_num": [1]}
    monkeypatch.setattr(pytesseract, "image_to_data", works)
    assert [ln.text for ln in read_layout(str(pdf), cfg)[0].lines] == ["नमो"]
    assert calls                     # the page was OCR'd again, not read empty from the cache


# --- two book pages printed side by side on one PDF page (round 4) ---
def _spread_pdf(path):
    import pymupdf
    doc = pymupdf.open()
    pg = doc.new_page(width=792, height=612)
    for i in range(6):
        pg.insert_text((60, 80 + 30 * i), f"left line {i + 1}")
        pg.insert_text((460, 80 + 30 * i), f"right line {i + 1}")
    doc.save(path)


def test_text_layer_spread_reads_left_page_then_right_page(tmp_path):
    from kruti.gatha_lines import gatha_config
    from kruti.layout import read_layout
    pdf = tmp_path / "spread.pdf"
    _spread_pdf(pdf)
    cfg = gatha_config({"layout_cache_dir": str(tmp_path / "c"), "min_indic_ratio": 0.0, "min_text_chars": 1})
    p = read_layout(str(pdf), cfg)[0]
    assert [ln.text for ln in p.lines] == [f"left line {i}" for i in range(1, 7)] + \
        [f"right line {i}" for i in range(1, 7)]
    assert p.width < 450 and all(ln.x1 <= p.width for ln in p.lines)   # one book page wide


def test_ocr_spread_is_read_as_two_halves(monkeypatch):
    """Tesseract joins the two pages' rows; each half is OCR'd on its own instead."""
    import io
    import pytesseract
    from PIL import Image, ImageDraw
    from kruti.gatha_lines import gatha_config
    from kruti.layout import _ocr
    img = Image.new("L", (1100, 850), 255)
    d = ImageDraw.Draw(img)
    for i in range(6):
        d.rectangle((80, 100 + 60 * i, 480, 130 + 60 * i), fill=0)
        d.rectangle((620, 100 + 60 * i, 1020, 130 + 60 * i), fill=0)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    widths = []

    def fake(im, **k):
        widths.append(im.size[0])
        return {"text": ["नमो"], "conf": [90], "left": [40], "top": [100], "width": [300],
                "height": [30], "block_num": [1], "par_num": [1], "line_num": [1]}
    monkeypatch.setattr(pytesseract, "image_to_data", fake)
    cfg = gatha_config({"ocr_dpi": 100})
    p = _ocr(buf.getvalue(), 1, 792, 612, cfg)
    assert len(widths) == 2 and max(widths) < 700
    assert len(p.lines) == 2 and p.width < 450


def test_landscape_page_with_text_across_the_middle_is_not_split(tmp_path):
    import pymupdf
    from kruti.gatha_lines import gatha_config
    from kruti.layout import read_layout
    pdf = tmp_path / "wide.pdf"
    doc = pymupdf.open()
    pg = doc.new_page(width=792, height=612)
    for i in range(6):
        pg.insert_text((60, 80 + 30 * i), f"one long line across the whole landscape page number {i + 1} end")
    doc.save(pdf)
    cfg = gatha_config({"layout_cache_dir": str(tmp_path / "c"), "min_indic_ratio": 0.0, "min_text_chars": 1})
    p = read_layout(str(pdf), cfg)[0]
    assert p.width == 792 and len(p.lines) == 6


# --- pages printed in one script are read again with that script's model alone ---
def _ocr_with(monkeypatch, by_lang):
    """OCR one blank page; by_lang: {lang: (line texts, confidence)}. Returns (page, langs used)."""
    import io
    import pytesseract
    from PIL import Image
    from kruti.gatha_lines import gatha_config
    from kruti.layout import _ocr
    used = []

    def fake(im, lang=None, **k):
        used.append(lang)
        texts, conf = by_lang[lang]
        return _tess([(t, 100, 100 + 60 * i, 400, 30, conf, 1, 1, i + 1) for i, t in enumerate(texts)])
    monkeypatch.setattr(pytesseract, "image_to_data", fake)
    buf = io.BytesIO()
    Image.new("L", (600, 800), 255).save(buf, "PNG")
    return _ocr(buf.getvalue(), 1, 432, 576, gatha_config({"ocr_dpi": 100})), used


ALL = "hin+guj+san"


def test_hindi_page_is_read_again_without_gujarati(monkeypatch):
    p, used = _ocr_with(monkeypatch, {
        ALL: (["इष्ट જાત तु पुत्र अमारै", "रयण करंड समान अनुपम"], 84),
        "hin": (["इष्ट कांत तु पुत्र अमारै", "रयण करंड समान अनुपम"], 88)})
    assert used == [ALL, "hin"]
    assert p.lines[0].text == "इष्ट જાત तु पुत्र अमारै"          # the rules keep this reading
    assert p.lines[0].alt == "इष्ट कांत तु पुत्र अमारै"          # the Excel shows this one
    assert p.lines[1].alt == "रयण करंड समान अनुपम" and p.confidence == 84


def test_page_with_lines_in_both_scripts_keeps_the_combined_reading(monkeypatch):
    p, used = _ocr_with(monkeypatch, {
        ALL: (["नमो अरिहंताणं नमो सिद्धाणं नमो आयरियाणं", "મનડું મોહ્યું પ્રભુ તારા દર્શનમાં"], 84)})
    assert used == [ALL] and [ln.alt for ln in p.lines] == ["", ""]


def test_page_without_stray_letters_is_read_once(monkeypatch):
    _, used = _ocr_with(monkeypatch, {ALL: (["रयण करंड समान अनुपम"], 90)})
    assert used == [ALL]


def test_joined_row_keeps_its_second_reading():
    a = Line("पहलो ભાગ,", 50, 100, 250, 120, 90, alt="पहलो भाग,")
    b = Line("बीजो भाग ॥1॥", 300, 102, 500, 121, 80)
    assert order_lines([a, b], width=600)[0].alt == "पहलो भाग, बीजो भाग ॥1॥"


def test_worse_single_script_reading_is_not_used(monkeypatch):
    p, _ = _ocr_with(monkeypatch, {ALL: (["रयण करंड समान અનુ"], 90), "hin": (["रय"], 40)})
    assert p.lines[0].alt == ""


def test_highlights_are_not_drawn_into_the_page_image(tmp_path, monkeypatch):
    import io
    import pymupdf
    import kruti.layout as layout
    from PIL import Image
    from kruti.gatha_lines import gatha_config
    pdf = tmp_path / "marked.pdf"
    doc = pymupdf.open()
    pg = doc.new_page()
    pg.draw_rect(pymupdf.Rect(300, 300, 310, 310))
    pg.add_highlight_annot(pymupdf.Rect(50, 50, 200, 100))
    doc.save(pdf)
    seen = []

    def fake(png, no, w, h, cfg, dpi=None):
        seen.append(Image.open(io.BytesIO(png)).convert("RGB").getpixel((200, 150)))
        return layout.PageLayout(no, "ocr", 90, w, h, [])
    monkeypatch.setattr(layout, "_ocr", fake)
    layout.read_layout(str(pdf), gatha_config({"layout_cache_dir": str(tmp_path / "c"),
                                              "force_ocr": True, "ocr_dpi": 144}))
    assert seen == [(255, 255, 255)]



def _huge_page_pdf(path):
    """A 61-inch page, like a scan saved with the wrong page size: at 300 dpi it is
    336 million pixels, which MuPDF refused ("Overly large image")."""
    import pymupdf
    doc = pymupdf.open()
    pg = doc.new_page(width=4400, height=4400)
    pg.draw_rect(pymupdf.Rect(100, 100, 4300, 4300))      # something to OCR
    doc.save(path)


def test_huge_page_is_rendered_small_enough_to_ocr_feature_2(tmp_path, monkeypatch):
    import io
    import kruti.layout as layout
    from PIL import Image
    from kruti.extract import MAX_OCR_PIXELS
    from kruti.gatha_lines import gatha_config
    pdf = tmp_path / "huge.pdf"
    _huge_page_pdf(pdf)
    seen = []

    def fake(png, no, w, h, cfg, dpi=None):
        seen.append((Image.open(io.BytesIO(png)).size, dpi))
        return layout.PageLayout(no, "ocr", 90, w, h, [])
    monkeypatch.setattr(layout, "_ocr", fake)
    pages = layout.read_layout(str(pdf), gatha_config({"layout_cache_dir": str(tmp_path / "c"),
                                                       "force_ocr": True}))
    (wpx, hpx), dpi = seen[0]
    assert pages[0].source == "ocr" and wpx * hpx <= MAX_OCR_PIXELS and dpi < 300
    assert abs(wpx - 4400 * dpi / 72) <= 1          # positions are scaled back with this dpi


def test_huge_page_is_rendered_small_enough_to_ocr_feature_1(tmp_path, monkeypatch):
    import io
    import kruti.extract as extract
    from PIL import Image
    from kruti.config import merged
    pdf = tmp_path / "huge.pdf"
    _huge_page_pdf(pdf)
    seen = []

    def fake(png, no, cfg):
        seen.append(Image.open(io.BytesIO(png)).size)
        return extract.PageText(no, "ocr", 90, "x")
    monkeypatch.setattr(extract, "_ocr_png", fake)
    cfg = merged({"cache_dir": str(tmp_path / "c"), "force_ocr": True})
    pages = extract.extract_book(str(pdf), cfg)
    assert pages[0].text == "x" and seen[0][0] * seen[0][1] <= extract.MAX_OCR_PIXELS


def _page(w, h, image=None):
    """A page w x h points, optionally covered by a scan of image=(px wide, px high)."""
    import pymupdf

    class Page:
        rect = pymupdf.Rect(0, 0, w, h)

        def get_image_info(self):
            return [{"bbox": (0, 0, w, h), "width": image[0], "height": image[1]}] if image else []
    return Page()


def test_every_page_that_fits_keeps_the_chosen_dpi():
    from kruti.extract import ocr_dpi_for
    assert ocr_dpi_for(_page(595, 842), {"ocr_dpi": 300}) == 300           # A4
    assert ocr_dpi_for(_page(1191, 1684), {"ocr_dpi": 600}) == 600         # A2 at 600 dpi
    assert ocr_dpi_for(_page(2600, 2600), {"ocr_dpi": 300}) == 300         # 36 inches square


def test_huge_page_is_read_at_its_scan_resolution():
    from kruti.extract import MAX_OCR_PIXELS, ocr_dpi_for
    # 61 inches wide with a 12222-pixel scan: 200 dpi, exactly the scan's pixels
    assert round(ocr_dpi_for(_page(4400, 4400, image=(12222, 12222)), {"ocr_dpi": 300})) == 200
    # a scan is not blown up further: Tesseract reads blown-up letters worse
    assert ocr_dpi_for(_page(4400, 4400, image=(3000, 3000)), {"ocr_dpi": 300}) == 3000 / (4400 / 72)
    # a low-resolution scan is drawn 2x, as 300 dpi does to a 150-dpi scan
    assert ocr_dpi_for(_page(4400, 4400, image=(1000, 1000)), {"ocr_dpi": 300}) == 2000 / (4400 / 72)
    # more detail than can be OCR'd at once: as much as fits
    dpi = ocr_dpi_for(_page(4400, 4400, image=(18000, 18000)), {"ocr_dpi": 300})
    assert 200 < dpi < 300 and (dpi * 4400 / 72) ** 2 <= MAX_OCR_PIXELS
    # not a scan (print drawn on the page): enough pixels for small print
    assert round(ocr_dpi_for(_page(4400, 4400), {"ocr_dpi": 300})) == 103


def test_very_long_page_stays_under_tesseract_side_limit():
    from kruti.extract import MAX_OCR_SIDE, ocr_dpi_for
    dpi = ocr_dpi_for(_page(600, 9000), {"ocr_dpi": 300})                  # a 125-inch scroll
    assert dpi * 9000 / 72 <= MAX_OCR_SIDE


def test_pages_read_before_the_single_script_pass_are_read_again(tmp_path):
    p = tmp_path / "c.jsonl"
    row = {"source": "ocr", "confidence": 80.0, "width": 400, "height": 600, "lines": []}
    rows = [dict(row, page=1, v=2), dict(row, page=2, v=3), dict(row, page=3, v=4, source="text"),
            dict(row, page=4, v=3, source="text")]           # read before OCR layers were told apart
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    assert sorted(_read_cache(str(p), page_count=5)) == [2, 3]


def test_single_script_reading_may_score_a_little_lower(monkeypatch):
    """Page 4 of the customer's book: 85.3 combined, 81.5 Hindi alone - and Hindi is right."""
    p, _ = _ocr_with(monkeypatch, {ALL: (["सार संभाल જરે सुविशेष"], 85.3),
                                   "hin": (["सार संभाल करै सुविशेष"], 81.5)})
    assert p.lines[0].alt == "सार संभाल करै सुविशेष"


def test_text_layer_made_by_ocr_software_is_told_apart():
    from kruti.layout import is_ocr_layer

    def d(*fonts):
        return {"blocks": [{"type": 0, "lines": [{"bbox": (0, 0, 9, 9), "spans": [
            {"text": "नमो अरिहंताणं", "font": f} for f in fonts]}]}]}
    assert is_ocr_layer(d("GlyphLessFont")) and is_ocr_layer(d("ABCDEF+GlyphLessFont", "GlyphLessFont"))
    assert not is_ocr_layer(d("Mangal")) and not is_ocr_layer(d("Mangal", "Mangal", "GlyphLessFont"))
