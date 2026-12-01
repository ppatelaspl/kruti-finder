"""Gatha Lines: Kruti and gathas from classed lines.   Run:  python -m pytest tests"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from kruti.gatha import Gatha, confidence, split_gathas      # noqa: E402
from kruti.gatha_lines import TLine, gatha_config, mark_text  # noqa: E402
from kruti.krutis import verse_pattern                        # noqa: E402

CFG = gatha_config(None)
_PAT = verse_pattern("")


def L(text, kind="verse", page=1, gap=0.0, conf=90.0, indent=0.1, source="ocr"):
    from kruti.gatha_lines import _marks
    marks = _marks(_PAT, text) if kind == "verse" else []
    from kruti.normalize import light_normalize
    return TLine(page, text, light_normalize(text), kind, conf, source, gap, indent, 0.6, marks)


def gathas(lines):
    return [g for k in split_gathas(lines, CFG) for g in k.gathas]


def numbered(n, prefix="पद"):
    """n gathas of two lines each: "<prefix> i क," / "<prefix> i ख ॥i॥"."""
    out = []
    for i in range(1, n + 1):
        out += [L(f"{prefix} {i} क,"), L(f"{prefix} {i} ख ॥{i}॥")]
    return out


def test_numbered_gathas_first_and_last_line():
    ks = split_gathas([L("शांतिनाथ स्तवन", "heading")] + numbered(3), CFG)
    assert len(ks) == 1 and ks[0].title == "शांतिनाथ स्तवन"
    g = ks[0].gathas
    assert [x.no for x in g] == ["1", "2", "3"]
    assert (g[1].first, g[1].last) == ("पद 2 क,", "पद 2 ख ॥2॥")
    assert all(x.how == "Numbered verse" for x in g)


def test_tune_line_not_in_gatha_one():
    ks = split_gathas([L("शांतिनाथ स्तवन", "heading"), L("राग - आशावरी", "tune")] + numbered(2), CFG)
    assert ks[0].gathas[0].first == "पद 1 क,"


def test_explanation_between_gathas_skipped():
    prose = [L("भावार्थ- हे प्रभु आप", "prose"), L("जगत के नाथ हैं और", "prose"),
             L("सबका कल्याण करते हैं।", "prose")]
    g = numbered(3)
    ks = split_gathas([L("स्तवन", "heading")] + g[:2] + prose + g[2:4] + prose + g[4:], CFG)
    assert len(ks) == 1
    assert [x.no for x in ks[0].gathas] == ["1", "2", "3"]
    assert "next to prose" in ks[0].gathas[1].checks


def test_quoted_verse_inside_explanation_ignored():
    g = numbered(3)
    quote = [L("अर्थ: जैसे कहा है “ धर्म मंगल ॥2॥ ” ऐसा", "prose")]
    ks = split_gathas([L("स्तवन", "heading")] + g[:2] + quote + g[2:], CFG)
    assert [x.no for x in ks[0].gathas] == ["1", "2", "3"]


def test_restart_at_one_starts_new_kruti():
    ks = split_gathas(numbered(3) + numbered(2, "अन्य"), CFG)
    assert [len(k.gathas) for k in ks] == [3, 2]
    assert ks[1].gathas[0].first == "अन्य 1 क,"


def test_part_heading_keeps_kruti():
    ks = split_gathas(numbered(2) + [L("ढाल बीजी", "part")] + numbered(2, "बीजी"), CFG)
    assert len(ks) == 1
    assert [(x.part, x.no) for x in ks[0].gathas] == [("", "1"), ("", "2"), ("ढाल बीजी", "1"),
                                                      ("ढाल बीजी", "2")]


def test_garbled_number_inferred():
    lines = numbered(3)
    lines[3] = L("पद 2 ख ॥]॥")
    g = gathas(lines)
    assert g[1].no == "2" and g[1].how == "Number inferred (OCR garbled)"
    assert g[0].how == g[2].how == "Numbered verse"


def test_misread_number_fixed_by_sequence():
    lines = numbered(5)
    lines[7] = L("पद 4 ख ॥5॥")              # OCR read 4 as 5; the next one is 5 again
    g = gathas(lines)
    assert [x.no for x in g] == ["1", "2", "3", "4", "5"]
    assert g[3].how == "Number inferred (OCR garbled)"


def test_unnumbered_by_gap():
    lines = []
    for i in range(4):
        lines += [L(f"पंक्ति {i} क,", gap=1.2 if i else 0.0), L(f"पंक्ति {i} ख ।")]
    g = gathas([L("पद", "heading")] + lines)
    assert [x.no for x in g] == ["(1)", "(2)", "(3)", "(4)"]
    assert all(x.how == "No number - gap" for x in g)
    assert (g[2].first, g[2].last) == ("पंक्ति 2 क,", "पंक्ति 2 ख ।")


def test_unnumbered_by_indent():
    lines = []
    for i in range(4):
        lines += [L(f"पंक्ति {i} क,", indent=0.1), L(f"पंक्ति {i} ख ।", indent=0.25)]
    g = gathas([L("पद", "heading")] + lines)
    assert len(g) == 4 and g[1].first == "पंक्ति 1 क,"
    assert all(x.how == "No number - gap" for x in g)


def test_unnumbered_by_line_count():
    ends = [",", ";", ",", "॥"] * 2
    lines = [L(f"पंक्ति {'कखगघङचछज'[i]} {e}") for i, e in enumerate(ends)]
    g = gathas([L("पद", "heading")] + lines)
    assert len(g) == 2 and all(x.how == "No number - line count" for x in g)
    assert (g[1].first, g[1].last) == ("पंक्ति ङ ,", "पंक्ति ज ॥")


def test_unnumbered_without_agreeing_ends_not_split():
    lines = [L(f"पंक्ति {i}") for i in range(8)]
    assert split_gathas([L("पद", "heading")] + lines, CFG) == []


def test_run_on_line_splits_at_marks():
    g = gathas([L("स्तवन", "heading"), L("अ ब क ॥1॥ ड ए फ ॥2॥ ग ह इ ॥3॥")])
    assert [(x.first, x.last) for x in g] == [("अ ब क ॥1॥",) * 2, ("ड ए फ ॥2॥",) * 2,
                                              ("ग ह इ ॥3॥",) * 2]


def test_gatha_across_pages():
    lines = numbered(3)
    lines[3] = L("पद 2 ख ॥2॥", page=2)
    lines[4:] = [L(x.text, page=2) for x in lines[4:]]
    g = gathas([L("स्तवन", "heading")] + lines)
    assert g[1].pages == (1, 2) and "crosses pages" in g[1].checks
    assert g[0].pages == (1, 1)


def test_single_gatha_kruti_dropped():
    assert split_gathas([L("स्तवन", "heading")] + numbered(1), CFG) == []


def test_gujarati_numbers_and_script_kept():
    lines = [L("શ્રી મહસેન નરેશ નંદ,"), L("શશિ લાંછન ઉજ્જ્વલ વરણ ॥૧॥"),
             L("ધનુષ દોઢ સૈ માન ચારુ,"), L("આયુ બરસ દશ લાખ પૂર્વ ॥૨॥")]
    g = gathas([L("સ્તવન", "heading")] + lines)
    assert [x.no for x in g] == ["1", "2"]
    assert (g[0].first, g[0].last) == ("શ્રી મહસેન નરેશ નંદ,", "શશિ લાંછન ઉજ્જ્વલ વરણ ॥૧॥")


def test_no_heading_check_and_sources():
    g = gathas(numbered(2))
    assert "no heading" in g[0].checks
    g = gathas([L("स्तवन", "heading")] + [L(x.text, source="text", conf=100) for x in numbered(2)])
    assert g[0].source == "Text layer" and g[0].conf == 100 and g[0].checks == []


def test_confidence_levels():
    def mk(how, conf=95, checks=()):
        return Gatha("", "1", "a", "b", (1, 1), how, conf, "OCR", list(checks))
    assert confidence(mk("Numbered verse"), 70) == "High"
    assert confidence(mk("No number - gap"), 70) == "Medium"
    assert confidence(mk("Number inferred (OCR garbled)"), 70) == "Medium"
    assert confidence(mk("Numbered verse", checks=["crosses pages"]), 70) == "Medium"
    assert confidence(mk("No number - line count"), 70) == "Low"
    assert confidence(mk("Numbered verse", conf=60), 70) == "Low"
    assert confidence(mk("Numbered verse", checks=["a", "b"]), 70) == "Low"


def test_repeated_number_closing_an_explanation_is_not_a_gatha():
    lines = numbered(2)[:2] + [L("भावार्थ- आ गाथानो अर्थ", "prose"),
                               L("सिद्धांतमां कह्युं छे ए भाव ॥1॥")] + numbered(3)[2:]
    g = gathas([L("स्तवन", "heading")] + lines)
    assert [x.no for x in g] == ["1", "2", "3"]
    assert g[1].first == "पद 2 क,"


def test_first_number_of_a_part_misread():
    lines = [L("ढाल पांचमी", "part"), L("पद 1 क,"), L("पद 1 ख ॥9॥"), L("पद 2 क,"), L("पद 2 ख ॥2॥"),
             L("पद 3 क,"), L("पद 3 ख ॥3॥")]
    g = gathas([L("स्तवन", "heading")] + lines)
    assert [x.no for x in g] == ["1", "2", "3"] and g[0].how == "Number inferred (OCR garbled)"


def test_refrain_cue_read_as_a_number_is_not_a_mark():
    lines = []
    for i in range(1, 5):
        cue = L(f"પદ {i} ક, ३०")
        cue.marks = [(len(cue.text), 30)]      # a book numbering verses at the line end
        lines += [cue, L(f"પદ {i} ખ. રૂડા૦ ॥{i}॥")]
    g = gathas([L("સજ્ઝાય", "heading")] + lines)
    assert [x.no for x in g] == ["1", "2", "3", "4"]
    assert (g[1].first, g[1].last) == ("પદ 2 ક, ३०", "પદ 2 ખ. રૂડા૦ ॥2॥")


def test_recurring_cue_number_dropped_even_next_to_a_misread_number():
    lines, nums = [], [7, 8, 3, 10, 11, 12]              # 9 misread as 3
    for i, n in zip(range(7, 13), nums):
        cue = L(f"પદ {i} ક, ३०")
        cue.marks = [(len(cue.text), 30)]
        end = L(f"પદ {i} ખ. ધન્ય૦ {n}")
        end.marks = [(len(end.text), n)]
        lines += [cue, end]
    g = gathas([L("સજ્ઝાય", "heading")] + lines)
    assert len(g) == 6 and all(x.first.endswith("३०") for x in g)


def test_gatha_with_a_lost_number_is_split_by_the_usual_line_count():
    lines = numbered(5)
    lines[5] = L("पद 3 ख")                     # gatha 3's number lost in OCR
    g = gathas([L("स्तवन", "heading")] + lines)
    assert [x.no for x in g] == ["1", "2", "3", "4", "5"]
    assert (g[2].first, g[2].last) == ("पद 3 क,", "पद 3 ख")
    assert (g[3].first, g[3].last) == ("पद 4 क,", "पद 4 ख ॥4॥")
    assert g[2].how == "Number inferred (OCR garbled)"


def test_unnumbered_stanzas_end_at_their_refrain_cue():
    rows = ["વીર સંજમ લીયું રે, પંચસયા પરિવાર", "છઠ છઠ તપને પારણે રે,",
            "કરતાં ઉગ્ર વિહાર....જયંકર જીવો ગૌતમ સ્વામ.",
            "અષ્ટાપદ લબ્ધિએ ચડ્યા રે, વાંદ્યા જિન ચોવીસ", "જગ ચિંતામણી તિહાં કીયું રે",
            "સ્તવિયા શ્રી જગદીશ....જયંકર જીવો ગૌતમ સ્વામ.",
            "પનરસે તાપસ પારણે રે, ખીર ખાંડ ઘૃત ભરપુર", "અમિય જાસ અંગૂઠડો રે,",
            "ઉગ્યો કેવલસૂર....જયંકર જીવો ગૌતમ સ્વામ."]
    g = gathas([L("ગૌતમસ્વામીનું સ્તવન", "heading")] + [L(r) for r in rows])
    assert [(x.first, x.last) for x in g] == [(rows[0], rows[2]), (rows[3], rows[5]), (rows[6], rows[8])]
    assert all(x.how == "No number - gap" for x in g)


def test_restart_after_a_named_part_is_the_next_part():
    lines = [L("( દોહા )", "part")] + numbered(3) + numbered(3, "ઢાલ")
    ks = split_gathas([L("સંગ્રામ સોનીની સજઝાય", "heading")] + lines, CFG)
    assert len(ks) == 1 and len(ks[0].gathas) == 6
    assert ks[0].gathas[0].part == "( દોહા )" and ks[0].gathas[3].part != "( દોહા )"


def test_refrain_cue_ending_a_gatha_whose_number_was_lost():
    lines = []
    for i in range(1, 6):
        end = f"પદ {i} ખ રે. મનડુ'૦" + (f" ॥{i}॥" if i in (1, 5) else "")
        lines += [L(f"પદ {i} ક રે;"), L(end)]
    g = gathas([L("સજઝાય", "heading")] + lines)
    assert [x.no for x in g] == ["1", "2", "3", "4", "5"]
    assert g[2].first == "પદ 3 ક રે;"


def test_restart_inside_a_named_part_even_when_the_next_number_is_garbled():
    lines = [L("( દોહા )", "part")] + numbered(3) + numbered(4, "ઢાલ")
    lines[9] = L("ઢાલ 2 ખ ર")                      # gatha 2 of the dhal: number OCR'd as ર
    ks = split_gathas([L("સંગ્રામ સોનીની સજઝાય", "heading")] + lines, CFG)
    assert len(ks) == 1


def test_double_danda_at_every_half_line_is_not_a_verse_mark():
    rows = []
    for i in range(1, 4):
        rows += [L(f"पद {i} पहली पंक्ति लाल।।"), L(f"पद {i} दूसरी पंक्ति लाल।।"), L(f"{i}।।")]
    g = gathas([L("स्तवन", "heading")] + rows)
    assert [x.no for x in g] == ["1", "2", "3"]
    assert (g[1].first, g[1].last) == ("पद 2 पहली पंक्ति लाल।।", "पद 2 दूसरी पंक्ति लाल।। 2।।")


# ---- found on the tuning book B052034's front matter (title page, biography, editor's note)
def test_title_page_lines_are_not_unnumbered_gathas():
    rows = ["आशीर्वाद", "आचार्य भगवंत श्री जिनमणिप्रभसूरिजी म.", "संपादक", "मूल्य : 50 रुपये",
            "प्रतियाँ : 500", "प्रकाशन वर्ष : ईसवी सन्‌ 2016"]
    lines = [L(r, gap=1.2 if i % 2 == 0 and i else 0.0) for i, r in enumerate(rows)]
    assert split_gathas(lines, CFG) == []


def test_verses_quoted_inside_a_biography_are_left_out():
    prose = [L("उन्होंने इस विषय पर अनेक रचनाएँ कीं जिनमें से एक यह है", "prose")]
    quote = [L("प्रभु दर्शन थी दर्शन होय, अतिनिर्मल तिम पावन होय ।"),
             L("दर्शनथी दुःख जावे दूर, प्रगट हुवे सुख संपद पूर ।।3॥"),
             L("एहथी दूर टले कुविचार, उपजे दिल आनंद अपार ।"),
             L("उत्तम ध्यान नो कारण एह, तिम वलि सहज समाधि नो गेह।।4।")]
    after = [L("इस प्रकार उनकी भक्ति प्रकट होती है और आगे वे लिखते हैं", "prose")]
    assert split_gathas(prose + quote + after, CFG) == []


def test_several_quotes_in_one_biography_are_all_left_out():
    def prose(n):
        return [L(f"उन्होंने अनेक रचनाएँ कीं और यह पंक्ति {i} है", "prose") for i in range(n)]
    q1 = [L("प्रभु दर्शन थी दर्शन होय, पावन होय ।"), L("दर्शनथी दुःख जावे दूर, सुख पूर ।।3॥"),
          L("एहथी दूर टले कुविचार, आनंद अपार ।"), L("उत्तम ध्यान नो कारण एह, गेह।।4।")]
    q2 = [L("अनुभव दे दुय भेदनो रे, शुद्ध स्वरूप ।"), L("शुद्ध सदा मुझ दीजिये रे, विरूप ।।3॥।"),
          L("सुध अनुभव थी संपजे रे, व्यवहार ।"), L("निरविध ने तेहथी मले रे, सुखकार ।।4॥")]
    assert split_gathas(prose(3) + q1 + prose(4) + q2 + prose(2), CFG) == []


def test_prose_without_an_opener_ends_a_kruti():
    def prose(n):
        return [L(f"उन्होंने अनेक रचनाएँ कीं और यह पंक्ति {i} है", "prose") for i in range(n)]
    def quote(a):
        return [x for i in range(a, a + 3) for x in (L(f"पद {i} पहली पंक्ति ।"), L(f"पद {i} दूसरी पंक्ति ॥{i}॥"))]
    assert split_gathas(prose(3) + quote(3) + prose(4) + quote(7) + prose(3) + quote(2) + prose(2), CFG) == []


def test_refrain_cue_after_a_semicolon_does_not_end_the_gatha():
    rows = []
    for i in range(1, 4):
        rows += [L(f"पद {i} पहली पंक्ति सिरदार; ऐसें०।"), L(f"पद {i} दूसरी पंक्ति विचार।।एसें०।।{i}॥")]
    g = gathas([L("होरी", "heading")] + rows)
    assert [x.no for x in g] == ["1", "2", "3"]
    assert g[1].first == "पद 2 पहली पंक्ति सिरदार; ऐसें०।"


def test_the_same_garbled_number_on_every_stanza_is_renumbered():
    rows = []
    for i in range(1, 4):
        rows += [L(f"पद {i} पहली पंक्ति ;"), L(f"पद {i} दूसरी पंक्ति."), L("... हो साहिब ससनेहा. ॥9॥")]
    g = gathas([L("स्तवन", "heading")] + rows)
    assert [x.no for x in g] == ["1", "2", "3"]


def test_tune_line_after_a_finished_gatha_starts_a_new_kruti():
    lines = numbered(3) + [L("(राग - शत्रुंजय मंडन ऋषभ जिणंद दयाल.)", "tune")] + numbered(3, "स्तुति")
    lines[7:] = [L(x.text.replace("॥1॥", "॥9॥")) if "॥1॥" in x.text else x for x in lines[7:]]
    ks = split_gathas([L("स्तवन", "heading")] + lines, CFG)
    assert [len(k.gathas) for k in ks] == [3, 3]


def test_last_piece_of_only_a_cue_and_number_joins_the_line_before():
    rows = [L("पद एक पहली पंक्ति रे,"), L("पद एक दूसरी पंक्ति रे. आज० 1. पद दो पहली रे,"),
            L("पद दो दूसरी पंक्ति काया रे."), L("आज० 2. पद तीन पहली रे,"), L("पद तीन दूसरी रे. आज० 3.")]
    g = gathas([L("स्तवन", "heading")] + rows)
    assert g[1].last == "पद दो दूसरी पंक्ति काया रे. आज० 2."


def test_garbled_last_number_before_the_next_kruti_is_kept():
    lines = numbered(4)
    lines += [L("પદ 5 ક રે,"), L("બોલતાં બેસતા સાંભરે રે, ખિમાવિજય જિન નામ રે. પ")]
    lines += numbered(3, "બીજું")
    ks = split_gathas([L("સ્તવન", "heading")] + lines, CFG)
    assert [len(k.gathas) for k in ks] == [5, 3]


def test_garbled_marks_between_consecutive_numbers_are_still_pruned():
    rows = []
    for i in range(1, 4):
        rows += [L(f"પદ {i} ક રે; ર"), L(f"પદ {i} ખ રે. ॥{i}॥")]     # "ર" after a half-line ;
    g = gathas([L("સજઝાય", "heading")] + rows)
    assert [x.no for x in g] == ["1", "2", "3"]


def test_tune_line_after_an_unfinished_last_gatha_still_starts_a_new_kruti():
    lines = numbered(3) + [L("પદ 4 ક,"), L("પદ 4 ખ. શ્રીબ પ"), L("(રાગ શાંતિજીનેશ્વર સાહિબા રે)", "tune")]
    lines += numbered(3, "બીજું")
    ks = split_gathas([L("સ્તવન", "heading")] + lines, CFG)
    assert [len(k.gathas) for k in ks] == [4, 3]
    assert ks[0].gathas[-1].first == "પદ 4 ક,"


def test_unnumbered_two_line_gathas_ending_in_a_full_stop():
    rows = []
    for i in "કખગઘ":
        rows += [L(f"શ્રી શ્રેયાંસ જિનવર {i} સાંભળો, એક મોરી અરદાસ,"), L(f"ઇણ ભવે જગમાં {i} દીઠો નહિ, વિલાસ.")]
    g = gathas([L("(રાગ શાંતિજીનેશ્વર સાહિબા રે)", "heading")] + rows)
    assert len(g) == 4 and all(x.how == "No number - line count" for x in g)


def test_dots_mark_right_before_a_numbered_refrain_line_is_dropped():
    rows = []
    for i in range(1, 4):
        a = L(f"પદ {i} પહેલી પંક્તિ")
        b = L(f"પદ {i} બીજી પંક્તિ...")
        b.marks = [(len(b.text), None)]
        c = L(f"મોહ રે ઉતારો મુનિરાજજી {i}")
        c.marks, c.fill = [(len(c.text), i)], 0.38
        rows += [a, b, c]
    g = gathas([L("સજઝાય", "heading")] + rows)
    assert [(x.first, x.last) for x in g][1] == ("પદ 2 પહેલી પંક્તિ", "મોહ રે ઉતારો મુનિરાજજી 2")


def test_refrain_cue_right_after_the_number_stays_with_its_gatha():
    g = gathas([L("सिज्झाय", "heading"), L("कलिल हवे दिन सातमे । अखुद दिन सात ॥"),
                L("अरबुदथी पेसी वधै। घनमांस कहात ॥ २१॥ उ० ॥ मांसतणी बोटी हुवे । अम्तासी"),
                L("प्रथम मास जिनवर कहे। मन धरो निस्संक ॥ २२ ॥ उ० ॥ सुथिर मांसबीजै")])
    assert g[0].last.endswith("॥ २१॥ उ० ॥") and g[1].first == "मांसतणी बोटी हुवे । अम्तासी"


def test_short_tail_of_a_hyphenated_word_joins_the_line_before():
    g = gathas([L("स्तवन", "heading"), L("सुणो भवि पुनम चद्‌ तो॥ भवी भाव धरीने वळतो पास जिणं-"),
                L("दतो ॥१॥ बीजी गाथा अहीं शरु थाय छे सुंदर तो"), L("बीजी गाथानी छेल्ली पंक्ति तो ॥२॥")])
    assert g[0].last == "सुणो भवि पुनम चद्‌ तो॥ भवी भाव धरीने वळतो पास जिणं- दतो ॥१॥"


def test_unnumbered_couplets_found_by_their_half_line_commas():
    rows = [L("ખડ ગી લંછન નાથજી, તુજ નામે ભય જાય;"), L("એક મને આરાધતાં, ભવભવનાં દુઃખ જાંય"),
            L("આસ ધરે જે તાહરી, તેહની કરીએ આશ,"), L("દાયક જાણી આવીયો, પૂરજો મારી આસ"),
            L("તાહરી આણ શિર ધરું, કરું ભક્તિ ત્રણ કાળ,"), L("પ્રેમે જિન વિનવે, કીર્તિચંદ્ર સંભાળ")]
    g = gathas([L("(૨)", "heading")] + rows)
    assert len(g) == 3 and g[1].first.startswith("આસ ધરે")


def test_unnumbered_stanzas_end_at_a_repeated_refrain_word():
    """"… સાથરે, સ્વા.": the same short refrain word closing line after line ends each gatha."""
    rows = ["સ્વામીજી સુજને સિધાચળ લેઈ ચાલ, હો ચાલ;", "વીએ ન કશી કર વામા, રોણે દીઠી છે, સ્વા.",
            "ઘોધાબંદર જઈ કરીરે વામા, મળીએ સૈયરકેરે સાથરે, સ્વા.",
            "પાલીતાણેનગરે જઈ કરીરે વામા, સફળ થઇ મુજ આશરે, સ્વા,",
            "ગીરી દેખી લોચન ઠર્યાં વામા, સફળ થયો અવતારરે, સ્વા.",
            "ઉંચાં દેરાં ચાંદીના રે વામા, ઉગમણે દરબારરે. સવા."]
    g = gathas([L("શ્રી સિદ્ધાચલ સ્તવન", "heading")] + [L(r) for r in rows])
    assert [(x.first, x.last) for x in g] == [(rows[0], rows[1])] + [(r, r) for r in rows[2:]]


def test_refrain_cue_after_the_number_does_not_start_the_next_gatha():
    """"…सदीव ।।१ ।।जगमे . |": the cue after the number is no part of gatha 2."""
    rows = [L("जनम ताड तरुवर पडे, फल संसारी जीव।"), L("मौत महीमें आय है, और न लखै सदीव ।।१ ।।जगमे . |"),
            L("गिर-सिर दिवला जोइया, चहुंदिशि बाजे पौन ।"), L("बलत अचंभा मानिया, बुझत अचंभा कौन ।।२ ।।जगमें . । ।"),
            L("जो छिन जाय सो आयु, निशि दिन ढूकै काल ।"), L("बाँधि सके तो है भला, पानी पहिली पाल ।। ३ ।।जगमे .।।")]
    g = gathas([L("भजन ६२", "heading")] + rows)
    assert [x.first for x in g] == [rows[0].text, rows[2].text, rows[4].text]


# --- customer's marked B052034, Kruti 84: one row per ढाल, whole first and last gatha ---
def _dhal(label, start, n):
    out = [L(label, "part")]
    for i in range(start, start + n):
        out += [L(f"गाथा {i} पहली,"), L(f"गाथा {i} बीजी रे।।{i}।।")]
    return out


def test_span_per_part_holds_the_whole_first_and_last_gatha():
    from kruti.gatha import spans
    ks = split_gathas([L("अणगार चौढालीया", "heading")] + _dhal("ढाल-1", 1, 3) + _dhal("ढाल-2", 4, 2), CFG)
    s = spans(ks[0])
    assert [(x.part, x.first_no, x.last_no, x.total) for x in s] == [("ढाल-1", "1", "3", 3),
                                                                     ("ढाल-2", "4", "5", 2)]
    assert s[0].first == "गाथा 1 पहली,\nगाथा 1 बीजी रे।।1।।"
    assert s[0].last == "गाथा 3 पहली,\nगाथा 3 बीजी रे।।3।।"
    assert s[1].first.startswith("गाथा 4") and s[1].last.startswith("गाथा 5")


def test_span_without_parts_is_one_per_kruti():
    from kruti.gatha import spans
    s = spans(split_gathas([L("स्तवन", "heading")] + numbered(4), CFG)[0])
    assert len(s) == 1 and (s[0].first_no, s[0].last_no, s[0].total) == ("1", "4", 4)


def test_two_parts_with_the_same_label_stay_two_spans():
    from kruti.gatha import spans
    ks = split_gathas([L("रास", "heading")] + _dhal("दुहा", 1, 2) + _dhal("दुहा", 1, 2), CFG)
    assert [x.total for x in spans(ks[0])] == [2, 2]


def test_refrain_before_gatha_one_belongs_to_it():
    from kruti.gatha import spans
    lines = [L("भविजन सांभलौ।"), L("आलस विषय निवारो रे, मन करी निर्मलो रे ।।टेर।।")] + numbered(3)
    s = spans(split_gathas([L("स्तवन", "heading")] + lines, CFG)[0])[0]
    assert s.total == 3
    assert s.first.split("\n") == ["भविजन सांभलौ।", "आलस विषय निवारो रे, मन करी निर्मलो रे ।।टेर।।",
                                   "पद 1 क,", "पद 1 ख ॥1॥"]


def test_refrain_after_a_gatha_is_not_a_gatha():
    g = numbered(3)
    refrain = [L("मोहन गारा सुण सुण पुत्रपियारा सुण सुण।"), L("वारि जाउं सुण सुण प्राण आधारा।।टेर।।")]
    out = gathas([L("स्तवन", "heading")] + g[:2] + refrain + g[2:])
    assert [x.no for x in out] == ["1", "2", "3"] and out[1].first == "पद 2 क,"


def test_refrain_label_does_not_start_a_new_kruti():
    g = numbered(4)
    ks = split_gathas([L("स्तवन", "heading")] + g[:4] + [L("आंकणी", "tune"),
                      L("सुणजो सहु कोय देवाणुप्पिया रे।।आंकणी।।")] + g[4:], CFG)
    assert len(ks) == 1 and [x.no for x in ks[0].gathas] == ["1", "2", "3", "4"]


def test_garbled_number_read_as_two_marks_is_one_gatha_end():
    g = numbered(3)
    g[1] = L("पद 1 ख रे।।[॥।")
    g[1].marks = [(10, None), (len(g[1].text), None)]       # as read on the customer's page
    out = gathas([L("स्तवन", "heading")] + g)
    assert [x.no for x in out] == ["1", "2", "3"]
    assert all(any(c.isalpha() for c in x.first) for x in out)


def test_numbering_continues_into_the_next_part_past_a_garbled_first_number():
    second = _dhal("ढाल-2", 12, 4)
    second[2] = L("गाथा 12 बीजी रे।।[2॥।")
    out = gathas([L("चौढालीया", "heading")] + _dhal("ढाल-1", 1, 11) + second)
    assert [x.no for x in out][10:] == ["11", "12", "13", "14", "15"]


def test_cue_after_the_last_number_is_kept_in_the_span():
    from kruti.gatha import spans
    g = numbered(3)
    g[5] = L("पद 3 ख ॥3॥ मो.")
    s = spans(split_gathas([L("स्तवन", "heading")] + g, CFG)[0])[0]
    assert s.last == "पद 3 क,\nपद 3 ख ॥3॥ मो."


def test_long_gatha_is_not_split_when_no_number_is_missing():
    g = numbered(5)
    long4 = [L("पद 4 क,"), L("पद 4 ख।"), L("माता मोरी सुणौ,"), L("वारि जाउं विचार ॥4॥")]
    out = gathas([L("स्तवन", "heading")] + g[:6] + long4 + g[8:])
    assert [x.no for x in out] == ["1", "2", "3", "4", "5"] and out[3].lines == 4


def test_lost_number_still_splits_the_joined_gathas():
    g = numbered(6)
    g[5] = L("पद 3 ख")                        # ॥3॥ lost: gathas 3 and 4 joined, ending ॥4॥
    out = gathas([L("स्तवन", "heading")] + g)
    assert [x.no for x in out] == ["1", "2", "3", "4", "5", "6"] and out[3].first == "पद 4 क,"


def test_refrain_marks_do_not_displace_a_garbled_number():
    """Page 145: "।।3]॥।" (two empty marks), then the refrain "…।।आंकणी।।" (two more)."""
    g = numbered(4)
    g[3] = L("पद 2 ख रे।।3]॥।")
    g[3].marks = [(10, None), (len(g[3].text), None)]
    refrain = L("सुणजो सहु कोय देवाणुप्पिया रे।।आंकणी।।")
    refrain.marks = [(31, None), (len(refrain.text), None)]
    out = gathas([L("स्तवन", "heading")] + g[:4] + [L("आंकणी", "tune"), refrain] + g[4:])
    assert [x.no for x in out] == ["1", "2", "3", "4"]
    assert out[1].full == "पद 2 क,\nपद 2 ख रे।।3]॥।" and out[2].first == "पद 3 क,"


# --- the second reading (one script's model): shown in the Excel, and a vote on numbers ---
def A(text, alt, **k):
    from kruti.gatha_lines import _marks
    t = L(text, **k)
    t.alt = alt
    nums = [n for _, n in _marks(_PAT, alt) if n is not None]
    t.alt_no = nums[-1] if nums else None
    return t


def test_excel_text_comes_from_the_second_reading():
    g = numbered(2)
    g[0] = A("इष्ट જાત तु पुत्र,", "इष्ट कांत तु पुत्र,")
    out = gathas([L("स्तवन", "heading")] + g)
    assert out[0].full.split("\n")[0] == "इष्ट कांत तु पुत्र,"


def test_line_holding_two_gathas_keeps_the_first_reading():
    run_on = A("पद एक ॥1॥ पद બે ॥2॥", "पद एक ॥1॥ पद दो ॥2॥")
    out = gathas([L("स्तवन", "heading"), run_on])
    assert [x.full for x in out] == ["पद एक ॥1॥", "पद બે ॥2॥"]


def test_second_reading_corrects_a_number_that_breaks_the_sequence():
    g = numbered(4)
    g[7] = A("पद 4 ख ॥5॥", "पद 4 ख ॥4॥")
    out = gathas([L("स्तवन", "heading")] + g)
    assert out[3].no == "4" and out[3].how == "Numbered verse"


def test_misread_number_between_its_neighbours_still_ends_its_gatha():
    """Page 145: ॥31॥ read as ॥37॥, between 30 and 32."""
    g = numbered(6)
    g[7] = L("पद 4 ख ॥37॥")
    out = gathas([L("स्तवन", "heading")] + g)
    assert [x.no for x in out] == ["1", "2", "3", "4", "5", "6"]


def test_title_comes_from_the_second_reading():
    ks = split_gathas([A("थावच्चापुत्र ઝળપાર चौढालीया", "थावच्चापुत्र अणगार चौढालीया", kind="heading")]
                      + numbered(2), CFG)
    assert ks[0].title == "थावच्चापुत्र अणगार चौढालीया"


def test_gatha_with_a_lost_number_before_a_refrain_is_not_thrown_away():
    g = numbered(4)
    g[3] = L("पद 2 ख")                                       # ॥2॥ lost
    out = gathas([L("स्तवन", "heading")] + g[:4] + [L("सुणजो सहु कोय रे।।आंकणी।।")] + g[4:])
    assert any("पद 2 क" in x.full for x in out)


def test_far_off_number_where_exactly_one_is_missing_is_that_gatha():
    """Page 145: 30, ॥31॥ read as 37, the refrain, then 32."""
    g = numbered(6)
    g[7] = L("पद 4 ख ॥37॥")
    out = gathas([L("स्तवन", "heading")] + g[:8] + [L("आंकणी", "tune"),
                 L("सुणजो सहु कोय रे।।आंकणी।।")] + g[8:])
    assert [x.no for x in out] == ["1", "2", "3", "4", "5", "6"] and out[4].first == "पद 5 क,"


def test_first_gathas_of_a_part_count_as_proof_that_no_number_is_missing():
    second = _dhal("ढाल-2", 12, 6)
    for i, t in ((2, "गाथा 12 बीजी रे।।[2॥।"), (4, "गाथा 13 बीजी रे।।[3॥।")):
        second[i] = L(t)
    second[5:5] = [L("माता मोरी सुणौ,"), L("वारि जाउं विचार,")]      # gatha 14 has four lines
    out = gathas([L("चौढालीया", "heading")] + _dhal("ढाल-1", 1, 11) + second)
    assert [x.no for x in out][11:] == ["12", "13", "14", "15", "16", "17"]


def test_opening_refrain_goes_to_the_kruti_that_restarts_at_one():
    """Bhajan books: no heading found, and the song opens with its टेक line."""
    tek = [L("जग में जीवन थोरा, रे अज्ञानी जागि ।।टेक ।।")]
    ks = split_gathas(numbered(3) + tek + numbered(3, "अन्य"), CFG)
    assert [len(k.gathas) for k in ks] == [3, 3]
    assert ks[1].gathas[0].full.startswith("जग में जीवन थोरा")


def test_joined_gathas_at_the_start_are_split_and_numbered_from_one():
    g = numbered(6)
    g[1], g[3] = L("पद 1 ख"), L("पद 2 ख")       # ॥1॥ and ॥2॥ lost, ॥3॥ garbled
    g[5] = L("पद 3 ख ॥]॥")
    out = gathas([L("स्तवन", "heading")] + g + [L("पद 7 क,"), L("पद 7 ख ॥7॥")])
    assert [x.first for x in out[:3]] == ["पद 1 क,", "पद 2 क,", "पद 3 क,"]
    assert all(int(x.no) >= 1 for x in out)


def test_start_of_a_part_that_restarts_is_no_proof():
    """B039544: the first gatha's own number was lost, so its inferred 1 proves nothing."""
    from kruti.gatha import _none_missing
    rows = [("", [], "1", "Number inferred (OCR garbled)", False, False, 0),
            ("", [], "2", "Number inferred (OCR garbled)", False, False, 0),
            ("", [], "3", "Numbered verse", False, False, 0)]
    assert not _none_missing(rows, 1)


def test_numbered_song_opening_is_never_dropped_as_a_refrain():
    g = numbered(2)
    song = [L("१४. सुन ज्ञानी प्राणी, श्री गुरू सीख सयानी ।।टेक ।।"),
            L("नरभव पाय विषय मति सेवो,"), L("ये दुरगति अगवानी ॥]॥")]       # its ॥1॥ garbled
    out = gathas([L("स्तवन", "heading")] + g + song + [L("अन्य क,"), L("अन्य ख ॥2॥")])
    assert any("सुन ज्ञानी प्राणी" in x.full for x in out)


def test_cue_read_as_a_number_without_dandas_is_not_the_missing_gatha():
    """B039544: "મારગ૦" read as a bare number; only "॥37॥" between dandas is a verse mark."""
    from kruti.gatha import _drop_stray_marks
    lines = [L("पद 1 ख ॥1॥"), L("पद 2 क. मारग 30"), L("पद 3 ख ॥3॥")]
    lines[1].marks = [(len(lines[1].text), 30)]
    _drop_stray_marks(lines)
    assert lines[1].marks == []


def test_second_reading_does_not_overrule_a_number_the_next_one_supports():
    """B039544: 1, (2 lost), 3, 4 - the second reading misreads 3 as 2."""
    g = numbered(5)
    g[3] = L("पद 2 ख")
    g[5] = A("पद 3 ख ॥3॥", "पद 3 ख ॥2॥")
    out = gathas([L("स्तवन", "heading")] + g)
    assert [x.no for x in out] == ["1", "2", "3", "4", "5"] and out[2].first == "पद 3 क,"


def test_part_printed_from_one_restarts_even_when_lost_numbers_look_like_counting_on():
    """B039544, after a part ending at 3: three lost numbers put 10, 11, 12 … in step with it."""
    from kruti.gatha import _continues, _fix_numbers
    raw = [1, 3, 4, None, 6, 8, 10, 11, 12, 13]
    assert not _continues(raw, 3)
    assert _fix_numbers(raw, 3)[0] == (1, False)
    assert _continues([None, 3, 4, 5, 6, 7, 8, 9, 20, 2, 22, 23], 11)      # the customer's ढाल-2


# --- groups separated by something other than ढाल / दुहा ---
def _from(start, n, prefix="पद"):
    out = []
    for i in range(start, start + n):
        out += [L(f"{prefix} {i} क,"), L(f"{prefix} {i} ख ॥{i}॥")]
    return out


def test_tune_line_with_numbers_counting_on_starts_a_group_of_the_same_kruti():
    from kruti.gatha import spans
    ks = split_gathas([L("स्तवन", "heading")] + numbered(4) + [L("(राग सारंग)", "tune")] + _from(5, 3), CFG)
    assert len(ks) == 1
    assert [(s.part, s.first_no, s.last_no) for s in spans(ks[0])] == [("", "1", "4"), ("(राग सारंग)", "5", "7")]


def test_heading_with_numbers_counting_on_starts_a_group_of_the_same_kruti():
    from kruti.gatha import spans
    ks = split_gathas([L("रास", "heading")] + numbered(4) + [L("कळश वर्णन", "heading")] + _from(5, 2), CFG)
    assert len(ks) == 1 and [(s.part, s.total) for s in spans(ks[0])] == [("", 4), ("कळश वर्णन", 2)]


def test_tune_line_with_numbers_from_one_is_still_a_new_kruti():
    ks = split_gathas([L("स्तवन", "heading")] + numbered(3) + [L("राग सारंग", "tune")] + numbered(3, "अन्य"), CFG)
    assert [len(k.gathas) for k in ks] == [3, 3]


def test_one_gatha_group_without_a_heading_joins_its_neighbour():
    """A single-gatha group is rare: without its own heading it is a wrong split."""
    from kruti.gatha import spans
    lines = [L("रास", "heading"), L("आरंभ क,"), L("आरंभ ख ॥1॥"), L("ढाल-1", "part")] + numbered(3)
    s = spans(split_gathas(lines, CFG)[0])
    assert [(x.part, x.total) for x in s] == [("ढाल-1", 4)] and s[0].first.startswith("आरंभ क")


def test_one_gatha_group_with_a_real_heading_stays_and_is_flagged():
    from kruti.gatha import spans
    s = spans(split_gathas([L("रास", "heading")] + numbered(3) + [L("कलश", "part"), L("अंत क,"),
                           L("अंत ख ॥1॥")], CFG)[0])
    assert [(x.part, x.total) for x in s] == [("", 3), ("कलश", 1)]
    assert "one-gatha group" in s[1].checks and "one-gatha group" not in s[0].checks


def _half_marked(n, **k):
    """n gathas whose first one also has an empty "।।" after its first half."""
    out = [L("पद 1 क,", **k), L("पद 1 आधा।।", **k), L("पद 1 ग,", **k), L("पद 1 घ।।1।।", **k)]
    out[1].marks = [(len(out[1].text), None)]
    for i in range(2, n + 1):
        out += [L(f"पद {i} क,", **k), L(f"पद {i} घ।।{i}।।", **k)]
    return out


def test_empty_mark_after_the_new_title_is_inside_gatha_one():
    ks = split_gathas([L("एक स्तवन", "heading")] + numbered(4) + [L("दो स्तवन", "heading")] + _half_marked(4), CFG)
    assert [x.no for x in ks[1].gathas] == ["1", "2", "3", "4"]
    assert ks[1].gathas[0].full.split("\n")[0] == "पद 1 क,"


def test_exact_text_has_no_lost_numbers_so_empty_marks_end_nothing():
    lines = [L("स्तवन", "heading", source="text")] + _half_marked(3, source="text")
    extra = L("पद 3 आधा।।", source="text")
    extra.marks = [(len(extra.text), None)]
    ks = split_gathas(lines[:-1] + [extra] + lines[-1:] + [L("पद 4 क ।।4।।", source="text")], CFG)
    assert [x.no for x in ks[0].gathas] == ["1", "2", "3", "4"]


def test_exact_text_without_numbers_keeps_its_empty_marks():
    lines = [L("स्तवन", "heading", source="text")]
    for i in range(3):
        t = L(f"पंक्ति {i} ख।।", source="text")
        t.marks = [(len(t.text), None)]
        lines += [L(f"पंक्ति {i} क,", source="text"), t]
    assert len(gathas(lines)) == 3


def test_refrain_cue_ends_no_gatha_where_exact_text_has_the_numbers():
    """B052034 Kruti 40 and 89: "… रे म०" ends a half-line; every gatha has its number."""
    lines = [L("स्तवन", "heading", source="text")]
    for i in range(1, 4):
        lines += [L(f"आतमलीन अनादि {i} म०", source="text"), L(f"तुरत तजी रे म०।।{i}।।", source="text")]
    assert [(x.no, x.lines) for x in gathas(lines)] == [("1", 2), ("2", 2), ("3", 2)]


def test_one_gatha_groups_in_a_row_that_count_on_are_one_group():
    """B052034 Kruti 28: "।। ढाल ।।" is printed above every gatha, numbered 1, 2, 3 …"""
    from kruti.gatha import spans
    lines = [L("पंचकल्याणक स्तवन", "heading")]
    for i in range(1, 5):
        lines += [L("।। ढाल ।।", "part"), L(f"पद {i} क,"), L(f"पद {i} ख ॥{i}॥")]
    s = spans(split_gathas(lines, CFG)[0])
    assert [(x.part, x.first_no, x.last_no, x.total) for x in s] == [("ढाल", "1", "4", 4)]
    assert "one-gatha group joined" in s[0].checks


def test_one_gatha_kalash_after_a_long_part_stays_its_own_group():
    from kruti.gatha import spans
    s = spans(split_gathas([L("रास", "heading")] + _dhal("ढाल-1", 1, 3) + _dhal("कलश", 4, 1), CFG)[0])
    assert [(x.part, x.total) for x in s] == [("ढाल-1", 3), ("कलश", 1)]


def test_bracketed_note_after_the_number_stays_with_its_gatha():
    g = numbered(3)
    g[5] = L("पद 3 ख ॥3॥ (युग्मम्)")
    out = gathas([L("स्तवन", "heading")] + g)
    assert [x.no for x in out] == ["1", "2", "3"] and out[2].full == "पद 3 क,\nपद 3 ख ॥3॥ (युग्मम्)"


def test_section_title_after_the_last_number_is_not_a_gatha():
    out = gathas([L("स्तवन", "heading")] + numbered(3) + [L("सज्झायादि संग्रह")])
    assert [x.no for x in out] == ["1", "2", "3"] and out[2].last == "पद 3 ख ॥3॥"


def test_last_gatha_whose_number_was_lost_is_kept():
    out = gathas([L("स्तवन", "heading")] + numbered(3) + [L("अंत पद क,"), L("अंत पद ख ।")])
    assert len(out) == 4 and out[3].first == "अंत पद क,"


def test_text_layer_made_by_ocr_can_lose_numbers_so_its_empty_marks_count():
    lines = [L("स्तवन", "heading", source="text")]
    for i in range(1, 5):
        t = L(f"पद {i} ख ॥{i}॥", source="text")
        if i == 3:                                          # its number was lost
            t = L("पद 3 ख ॥॥", source="text")
            t.marks = [(len(t.text), None)]
        lines += [L(f"पद {i} क,", source="text"), t]
    for t in lines:
        t.ocr_layer = True
    out = gathas(lines)
    assert [x.no for x in out] == ["1", "2", "3", "4"]
    assert not any(t.exact for t in lines)


# --- random pages of all the sample books (2026-12-01) ---
def test_closing_word_after_the_last_number_is_not_a_gatha():
    for end in ("॥ ३ ॥ इति ॥", "॥ ३ ॥ ઇતિ ॥", "॥ ३ ॥ इति पदम् ॥", "॥ ३ ॥ इति वर्द्धमान तप सज्झाय ॥"):
        out = gathas([L("पद", "heading")] + numbered(3)[:5] + [L(f"पद 3 ख {end}")])
        assert [x.no for x in out] == ["1", "2", "3"], end
        assert out[2].full.startswith("पद 3 क,"), end


def test_gatha_starting_with_iti_is_kept():
    g = numbered(2)
    g[1] = L("पद 1 ख ॥1॥ इति भीति ने रोग शोक, सवि दूर पणासे")
    g[2] = L("भोग संजोग सुबुद्धिता ॥2॥")
    out = gathas([L("पद", "heading")] + g[:3])
    assert len(out) == 2 and out[1].first.startswith("इति भीति")
