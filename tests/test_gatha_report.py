"""Gatha Lines: the Excel file.   Run:  python -m pytest tests"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from openpyxl import load_workbook                                       # noqa: E402

from kruti.gatha import GKruti, Gatha                                    # noqa: E402
from kruti.gatha_report import GATHA_COLUMNS, GATHA_SHEET, write_gatha_results  # noqa: E402
from kruti.report import GOLD, PINK                              # noqa: E402

EXPECTED = ["File Name", "Book Name", "Kruti No.", "Kruti Name", "Part", "Gatha No.",
            "Total Gathas", "First Line", "Last Line", "PDF Page", "Book Page", "Script",
            "Text Source", "OCR Confidence %", "How found", "Confidence", "Check", "Remarks"]


def g(no, pages=(4, 4), how="Numbered verse", conf=95.0, checks=(), first="क ख,", last="ग घ",
      part="", part_no=0):
    last = f"{last} ॥{no}॥"
    return Gatha(part, no, first, last, pages, how, conf, "OCR", list(checks), 2,
                 f"{first}\n{last}", part_no)


def test_one_row_per_part_with_the_whole_first_and_last_gatha(tmp_path):
    k1 = GKruti(1, "अणगार चौढालीया", [g("1", part="ढाल-1", part_no=1),
                                      g("2", checks=["long gatha"], part="ढाल-1", part_no=1),
                                      g("3", (4, 5), part="ढाल-1", part_no=1),
                                      g("4", (5, 5), part="ढाल-2", part_no=2),
                                      g("5", (5, 5), conf=60.0, part="ढाल-2", part_no=2)])
    k2 = GKruti(2, "", [g("(1)", (5, 5), "No number - gap", first="કખ,", last="ગઘ"),
                        g("(2)", (5, 5), "No number - line count", first="કખ,", last="ગઘ")])
    path = tmp_path / "Gatha_Results.xlsx"
    n = write_gatha_results(str(path), [("b.pdf", "Book B", {4: 12, 5: 13}, [k1, k2])])
    assert n == 3 and GATHA_COLUMNS == EXPECTED
    ws = load_workbook(path)[GATHA_SHEET]
    rows = list(ws.iter_rows(values_only=True))
    assert list(rows[0]) == EXPECTED and len(rows) == 4
    r1, r2, r3 = (dict(zip(EXPECTED, r)) for r in rows[1:])
    assert (r1["Part"], r1["Gatha No."], r1["Total Gathas"]) == ("ढाल-1", "1 - 3", 3)
    assert (r2["Part"], r2["Gatha No."], r2["Total Gathas"]) == ("ढाल-2", "4 - 5", 2)
    assert r1["First Line"] == "क ख,\nग घ ॥1॥" and r1["Last Line"] == "क ख,\nग घ ॥3॥"
    assert (r1["PDF Page"], r1["Book Page"]) == ("4-5", "12-13")
    assert (r1["Check"], r1["Confidence"]) == ("OK", "High")      # a middle gatha's note is not shown
    assert r2["OCR Confidence %"] == 60 and r2["Confidence"] == "Low"
    assert r3["Kruti No."] == 2 and r3["Script"] == "Gujarati"
    assert r3["How found"] == "No number - line count" and r3["Confidence"] == "Low"
    assert ws.cell(2, EXPECTED.index("First Line") + 1).alignment.wrap_text
    fills = {ws.cell(i, EXPECTED.index("Confidence") + 1).value:
             ws.cell(i, EXPECTED.index("Confidence") + 1).fill.fgColor.rgb for i in (2, 3)}
    assert fills["High"].endswith(GOLD) and fills["Low"].endswith(PINK)


def test_header_only_when_nothing_found(tmp_path):
    path = tmp_path / "Gatha_Results.xlsx"
    assert write_gatha_results(str(path), [("b.pdf", "Book B", {}, [])]) == 0
    rows = list(load_workbook(path)[GATHA_SHEET].iter_rows(values_only=True))
    assert rows == [tuple(EXPECTED)]
