# Kruti Finder

Kruti Finder reads PDF books (scanned or not) and lists **every Kruti it finds**, with the file and book name, title, Aadi Vakya, Ant Vakya and start/end page. Each Kruti is compared with the team's Kruti Excel and flagged:

- **Matched - same script:** in the Excel, printed in the same script (Devanagari or Gujarati) as the Excel entry;
- **Matched - other script:** in the Excel, but this book prints it in the other script;
- **New:** not in the Excel.

The same Kruti in several books, places or scripts shares one **Group ID**.

## Desktop app

Kruti Finder is a desktop app for **Windows 10/11 and Windows Server 2012 R2 or newer (also for many users over Remote Desktop), macOS (Apple silicon) and Ubuntu / Linux Mint / Debian**, with OCR built in.

- **Installing:** see [INSTALL.md](INSTALL.md).
- **Building the installers:** see [BUILD.md](BUILD.md). GitHub builds all three automatically.

The command-line version described below uses the same engine and gives identical results.

## How it works

1. **Read each page.** If the PDF has a proper Unicode text layer it is used directly. If the page is a scan, or the text layer is garbage (old legacy Gujarati/Hindi fonts, broken conjuncts), the page is OCR'd. OCR results are cached, so a stopped or repeated run never OCRs the same page twice.
2. **Clean up.** Running headers, footers and page numbers are removed, so they never leak into the Vakya text or break a Kruti that crosses a page.
3. **Split into Kruti.** A new Kruti starts wherever verse numbers restart at ॥1॥, or at a heading ending in a Kruti-type word (स्तवन, सज्झाय, गीत, पद …; configurable in `title_keywords`). Numbers garbled by OCR (॥[॥) are inferred from the sequence. For each Kruti the tool records:
   - **Title:** the heading lines above verse 1;
   - **Aadi Vakya:** the first verse;
   - **Ant Vakya:** the last verse;
   - **pages** and **number of verses**.
4. **Compare with the Excel.** Gujarati is converted to Devanagari and common spelling variants are treated as equal (ण/न, श/ष/स, ब/व, ी/ि …); the Excel's `#…#` markers and `{variant}` readings are ignored. Each Excel Kruti's Aadi Vakya and Ant Vakya are searched in the book with a fuzzy match, so OCR mistakes are tolerated (both must match ≥ 85%, in order, within 40 pages). A Kruti from the book that such a match covers gets the Excel's Kruti क्रमांक and name, and a *same script* or *other script* flag. An Excel Kruti matched in a book where no verse numbers split it out is still listed.
5. **Group copies.** Rows matched to the same Excel Kruti share a Group ID; new Kruti join the group whose text is most alike, across scripts.

## Command line: setup (one time)

Python 3.10+ is required.

```bash
pip install -r requirements.txt
```

Install Tesseract OCR with the Hindi, Gujarati and Sanskrit languages:

- **Windows:** use the UB-Mannheim installer (github.com/UB-Mannheim/tesseract/wiki). Tick *Hindi, Gujarati, Sanskrit* under "Additional language data". If `tesseract` is not on PATH, set `tesseract_cmd` in `config.yaml`.
- **Mac:** `brew install tesseract tesseract-lang`
- **Ubuntu:** `sudo apt install tesseract-ocr tesseract-ocr-hin tesseract-ocr-guj tesseract-ocr-san`

## Run

```bash
python kruti_finder.py --excel Kruti_Master.xlsx --books "D:\Books" --out output
```

`--books` takes PDF files and/or folders (sub-folders included). It writes one file: **`output/Kruti_Results.xlsx`**.

## Output: `Kruti_Results.xlsx`

One sheet, **Kruti Found**, one row per Kruti found in a book:

| Column | Meaning |
|---|---|
| Group No., Copy | The same Kruti in several books, places or scripts shares a Group No. (1, 2, 3 … in order of first appearance); Copy says which of how many ("2 of 3"). Rows of a group sit together, shaded as one block. |
| File Name, Book Name | The PDF file, and a readable book name (the PDF's title, or the file name without the library code and catalogue tags) |
| Kruti क्रमांक, Kruti Name | From the Excel when matched; for new Kruti the name is the heading read from the book |
| Aadi Vakya, Ant Vakya | The Kruti's first and last sentence, as printed in this book and in its own script (refrain cues and verse numbers are skipped) |
| PDF Start/End Page | Page numbers in the PDF file |
| Book Start/End Page | Page numbers printed in the book, read from its headers/footers (blank for front matter before page 1) |
| No. of Verses | Verses in this copy (the book's running Kruti serial number is not counted) |
| Script | Devanagari or Gujarati, as printed in this book |
| In Excel? | Matched - same script / Matched - other script / New |
| Match % | The weaker of the Aadi and Ant matches |
| Check | OK, or why a reviewer should look: no heading found, Aadi/Ant not one clear sentence, looks like an index/list, spans many pages, low OCR quality |
| Remarks | For the team (grey) |

**Kruti boundaries.** Books mark Kruti in different ways; all of these are recognised:
verse numbers between dandas (॥1॥, ।2।) or at a line end after dots (…1…, …2);
headings ending in a Kruti-type word (…लावणी, …स्तवन), matching a name in the Excel,
followed by verses restarting at 1, or followed by a bracketed serial (सुपार्श्वनाथ नु [7]).
Running page headers and page numbers are removed first. How verses end is detected
per book: bare numbers ("15." or a number closing the line) are used only in books that number
their verses that way throughout.

**Text that is not a Kruti is left out:** index/contents pages (many page numbers between few
words) and prose such as prefaces and explanations (no heading, fewer than two numbered verses,
long sentences). Anything that may still be a Kruti stays in, with the reason in Check.

## Gatha Lines (second tab; one row per group since 1.2.0)

A separate tool in the same app. It needs **no Excel**: it reads PDF books and writes
**`Gatha_Results.xlsx`**, one row per group of gathas of every Kruti it finds, or one row per Kruti
when it has one group. A group starts at a part heading (ढाल, दुहा, कलश …), a metre name (त्रोटक,
हरिगीत …), or a tune line or sub-heading the numbering goes on across. A group of one gatha is
rare: without its own heading it joins its neighbour, otherwise it is kept, and Check says so.

**First Line** holds the whole first gatha, including a refrain (टेर / आंकणी) printed before it, and **Last Line** the whole last gatha, one printed line per row
of text in the cell. **Gatha No.** is the range ("12 - 23") and **Total Gathas** counts that row's
gathas. When OCR mixes stray letters of another script into a page, the page is read again with its
own script alone: the Excel shows that cleaner text, while the first reading still decides where
gathas start and end. PDFs set in the old Walkman-Chanakya 90x fonts are not OCR'd: their exact
text is decoded (a page with an unknown character code is OCR'd instead). In both cases,
highlights and comments added to the PDF are ignored.

Preface, book details, explanations and the tune (raga/dhal)
lines under a heading are left out; a Kruti interrupted by an explanation continues after it.
Same languages and the same offline OCR as the first tab; feature 1's results are unchanged.

Columns: File Name, Book Name, Kruti No., Kruti Name, Part, Gatha No., Total Gathas,
First Line, Last Line, PDF Page, Book Page, Script, Text Source, OCR Confidence %,
How found, Confidence, Check, Remarks.

**Confidence** tells the reviewer which rows to check:

- **High:** the book numbers the first and last gatha, OCR quality is good, no warnings.
- **Medium:** the first or last gatha was split without a readable number, or one warning.
- **Low:** split only by line count, low OCR quality, or several warnings (see *Check*).

Accuracy on random pages from 58 of the sample PDFs, scored once before any fix was made from
them: 67% of first gathas and 56% of last gathas were right (1.1.0 rules on the same OCR: 61% and
41%). Other pages of these books had been used for tuning, so new books can score lower. See
tests/gatha_random/README.md. It varies by book: clean modern prints score far higher
(up to 95%+), while mixed-language stotras, unnumbered puja couplets and old or damaged scans
score lower. Gatha Lines drafts the rows for a reviewer: filter on *Confidence* and *Check*
and review rows before using them. Two book pages printed side by side on one PDF page
are read as two pages.

Command line: `python gatha_finder.py --books ./books --out ./output`

## Tuning (`config.yaml`)

- **Too few matches on good pages:** lower `found_threshold` to 80. Wrong matches: raise it to 90.
- **Too many tiny Kruti listed:** raise `min_verses`.
- **Kruti wrongly split or fused:** add the book's Kruti-type words to `title_keywords`.
- **Copies not grouped (or different Kruti grouped):** lower (or raise) `duplicate_threshold`.
- **Machine slows down during OCR:** keep `ocr_workers: 2` on 8 GB RAM machines. Use 4–6 on a 16–32 GB desktop.
- **Poor OCR confidence across many books:** set `ocr_engine: google_vision` (see below).

## Scale and cost (estimates, verify on a pilot)

- **OCR with Tesseract** takes about 1.5–3 s per page with 4 parallel jobs on a 4-core PC. For example, 30,000 scanned pages is roughly 12–25 hours. It can run overnight and resumes from the cache if interrupted.
- **Google Cloud Vision** (`ocr_engine: google_vision`) is much better on old prints and fast. At roughly US$1.50 per 1,000 pages at time of writing, 30,000 pages is about US$45. Needs `pip install google-cloud-vision` and a service-account key in `GOOGLE_APPLICATION_CREDENTIALS`.
  > This engine has **not been tested** against real books yet. Try it on one book first.

## Known limits

- **Manuscript or old-script pages** (handwritten, padimatra, heavily damaged) are not read reliably by any off-the-shelf OCR. Rows from such pages are marked "OCR Quality: Low".
- **Splitting relies on verse numbers and headings.** Kruti printed without verse numbers or a type-word heading (e.g. a single unnumbered doha) are not detected.
- **Titles are a first draft.** They may include a raga/dhal line or miss a title placed below verse 1, and always need a reviewer's check.
- **Gatha Lines drafts rows for a reviewer.** Kruti in old or poor scans are often missed, merged or split in the wrong place, and songs without gatha numbers can be missed. Check every row; High rows can be wrong too.
- **One book = one PDF.** If a book is split across several PDFs, a Kruti crossing the split is listed in both parts.
