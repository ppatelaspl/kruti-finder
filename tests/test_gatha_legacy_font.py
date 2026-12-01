"""Gatha Lines: exact text of old-font (Walkman-Chanakya) PDFs.   Run:  python -m pytest tests

Every expected value was read from the printed page (B052034), not from OCR."""
import sys
import unicodedata
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from kruti.legacy_font import decode, is_legacy_font, legacy_lines      # noqa: E402

LINES = [
    ("vkyl fo\"k; fuokjks js] eu djh fueZyks js AAVsjAA", "आलस विषय निवारो रे, मन करी निर्मलो रे ।।टेर।।"),
    ("jkt djS frgka ;nqifr js] Ñ\".k ujslj lkjks jsAA1AA", "राज करै तिहां यदुपति रे, कृष्ण नरेसर सारो रे।।1।।"),
    ("foyiarh dgs iq=k us js] nhu o;.k bZf.k Hkkrks jsAA11AA", "विलपंती कहे पुत्र ने रे, दीन वयण ईणि भातो रे।।11।।"),
    ("b\"V dkar rq iq=k vekjS] ,dt NS cgq ekU;kSA", "इष्ट कांत तु पुत्र अमारै, एकज छै बहु मान्यौ।"),
    ("j;.k djaM leku vuqie] nqyZHk njl.k tk.kkSAA12AA", "रयण करंड समान अनुपम, दुर्लभ दरसण जाणौ।।12।।"),
    ("o.k bPNk;S vuqefr vkih] ekrk fi.k fr.k okjSAA23AA eks-", "वण इच्छायै अनुमति आपी, माता पिण तिण वारै।।23।। मो."),
    ("izHkq vkiS FkkoPpk lqr Hk.kh] f'k\"; i.kS rs lkèkq gtkj jsA", "प्रभु आपै थावच्चा सुत भणी, शिष्य पणै ते साधु हजार रे।"),
    ("lSyxiqj uS gks ikls leksl;kZ] u`i m|ku e>kjAA39AA", "सैलगपुर नै हो पासे समोसर्या, नृप उद्यान मझार।।39।।"),
    ("eqfu xq.k xk;k gks vkre fgr Hk.kh] lhl {kekdY;k.k AA53AA", "मुनि गुण गाया हो आतम हित भणी, सीस क्षमाकल्याण ।।53।।"),
    ("FkkoPpkiq=k v.kxkj pkS<kyh;k", "थावच्चापुत्र अणगार चौढालीया"),
    ("{kekdY;k.k Ñfr laxzg ¹Hkkx&ûº @ 143", "क्षमाकल्याण कृति संग्रह [भाग-१] / 143"),
]
WORDS = [("'kq¼", "शुद्ध"), ("½f¼", "ऋद्धि"), ("J¼k", "श्रद्धा"), ("fl¼", "सिद्ध"), ("LiwQ²r", "स्फूर्तिं"),
         ("¯d", "किं"), ("lalkjok£èk", "संसारवार्धि"), ("vg±", "अर्हं"), ("xb±A", "गईं।"), ("iwo±", "पूर्वं"),
         ("m¡Q", "ऊँ"), ("mQrjS", "ऊतरै"), (",s¡", "ऐँ"), ("gw¡", "हूँ"), ("rokÄõ", "तवाङ्ग"), ("iÄ~dta", "पङ्कजं"),
         ("o`\"kHkkÄï", "वृषभाङ्क"), ("iêð/j", "पट्टधर"), ("iê~Vs", "पट्टे"), ("egkjk\"Vª", "महाराष्ट्र"),
         ("cwÖ;ks", "बूझ्यो"), ("iq×t", "पुञ्ज"), ("ftusÜoj", "जिनेश्वर"), ("ikÜoZukFk", "पार्श्वनाथ"),
         ("Ük`axkjd]", "शृंगारक,"), ("ßha", "ह्रीं"), ("fß", "ह्रि"), ("cká", "बाह्य"), ("ân;", "हृदय"),
         ("czã", "ब्रह्म"), ("pUæ", "चन्द्र"), ("fç;", "प्रिय"), ("è;ku", "ध्यान"), ("v‰qr", "अद्भुत"),
         ("mŠkl]", "उल्लास,"), ("ys•", "लेख"), ("eqík", "मुद्दा"), ("iÁk", "पद्मा"), ("HksVÔk", "भेट्या"),
         ("oÕ;sZ]", "वर्य्ये,"), ("vtÏ", "अजस्र"), ("v\"VkfÉdk", "अष्टाह्निका"), ("x`Ê", "गृह्ण"),
         ("j¿fi", "रऽपि"), ("eúAAöAA", "म०।।६।।"), ("i<+", "पढ़"), ("d%\\", "कः?"), ("f}t", "द्विज"),
         ("^gfj*", "‘हरि’"), ("cÙkhl", "बत्तीस"), ("d;kSZ", "कर्यौ"), ("y{;", "लक्ष्य"), ("fØ;k", "क्रिया"),
         ("mn~?kks\"k.kk", "उद्घोषणा"), ("nqDdjdkjh", "दुक्करकारी"), (";ksX;", "योग्य"), ("vkSj", "और")]


@pytest.mark.parametrize("raw,want", LINES + WORDS)
def test_decode(raw, want):
    assert decode(raw) == unicodedata.normalize("NFC", want)


def test_unknown_code_is_refused():
    assert decode("jke €") is None


def test_only_the_checked_font_family():
    assert is_legacy_font("ABCDEF+Walkman-Chanakya905Bold") and is_legacy_font("WalkmanChanakya902Normal")
    assert not is_legacy_font("Chanakya") and not is_legacy_font("KrutiDev010")


def _d(*lines):
    return {"blocks": [{"type": 0, "lines": [
        {"bbox": (10, 20 * i, 200, 20 * i + 14), "spans": [{"text": t, "font": f} for t, f in spans]}
        for i, spans in enumerate(lines)]}]}


WC = "Walkman-Chanakya905Norma"


def test_page_lines_are_decoded_across_spans():
    got = legacy_lines(_d([("Hkfotu lka", WC), ("HkykSA", WC)], [("Arial ", "Arial")] * 0 + [("jke", WC)]))
    assert [ln.text for ln in got] == ["भविजन सांभलौ।", "राम"] and got[0].conf == 100


def test_page_with_an_unknown_code_or_mostly_another_font_goes_to_ocr():
    assert legacy_lines(_d([("jke €", WC)])) is None
    assert legacy_lines(_d([("jke", WC)], [("A long line in some other font", "Arial")])) is None
    assert legacy_lines(_d([("only Latin", "Arial")])) is None


def test_read_layout_uses_the_exact_text(tmp_path, monkeypatch):
    import pymupdf
    import kruti.layout as layout
    from kruti.gatha_lines import gatha_config
    pdf = tmp_path / "b.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Hkfotu lkaHkykSA " * 5)
    doc.save(pdf)
    real = layout.legacy_lines
    monkeypatch.setattr(layout, "legacy_lines", lambda d: real(_d([("Hkfotu lkaHkykSA " * 5, WC)])))
    monkeypatch.setattr(layout, "_ocr", lambda *a: pytest.fail("OCR was used"))
    p = layout.read_layout(str(pdf), gatha_config({"layout_cache_dir": str(tmp_path / "c")}))[0]
    assert p.source == "text" and p.lines[0].text.startswith("भविजन सांभलौ।")


@pytest.mark.parametrize("raw,want", [
    ("=kQekad&", "क्रमांक-"), ("vuq=kQe", "अनुक्रम"), ("vk=kaQn", "आक्रंद"),      # the hook: त्र → क्र
    ("HkfÙkQijd", "भक्तिपरक"), ("eqÙkQ", "मुक्त"), ("iafÙkQ", "पंक्ति"),            # … and त्त → क्त
    ("foHkfÙkQ;ksa", "विभक्तियों"), ("iQyLo:i", "फलस्वरूप"),
    ("ijksèoZflf¼lkSèkewfèZu", "परोर्ध्वसिद्धिसौधमूर्ध्नि"), ("lwfjo;kZs", "सूरिवर्यो"),
    ("Iakpk.kqa", "पंचाणुं"), ("IkqoZ]", "पुर्व,"), ("uke % jke", "नाम : राम"),
    ("vkkn;ksZ]", "आादर्यो,"),                                       # misprinted so in the book
])
def test_hooks_reph_and_signs_seen_in_the_whole_book(raw, want):
    assert decode(raw) == unicodedata.normalize("NFC", want)


def test_o_sign_stored_in_reverse_order():
    assert decode("nsk\"k") == "दोष"
