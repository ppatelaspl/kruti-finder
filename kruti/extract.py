"""Extract page text from PDFs.

Each page is first read from its text layer. If that layer is missing or looks like a
legacy (non-Unicode) Indic font - which copies out as Latin garbage - the page is OCR'd.
Pages are processed one at a time; OCR runs on a small thread pool (Tesseract is a
separate process, so threads are enough and keep memory flat). Every finished page is
appended to a per-book cache, so a cancelled or crashed run resumes where it stopped.
"""
import hashlib
import io
import json
import logging
import os
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, asdict

import pymupdf

log = logging.getLogger(__name__)
CACHE_VERSION = 3
_USER_OMP_LIMIT = os.environ.get("OMP_THREAD_LIMIT")

# A page rendered at ocr_dpi can be too big to OCR when the PDF declares a huge page (a
# scan saved with the wrong size, or a poster): a 61-inch page at 300 dpi is 337 million
# pixels, which MuPDF refuses ("Overly large image") and Pillow rejects as a decompression
# bomb. Every page that fits these limits is rendered exactly as before. A page that does
# not is rendered at its scan's own resolution: exactly the pixels the scanner captured,
# as if the page had its true size (drawing it bigger blows the letters up, and Tesseract
# reads blown-up letters worse). A low-resolution scan is drawn at twice its resolution,
# as 300 dpi does to a 150-dpi scan of a normal-size page. Tested on 600, 300 and 150 dpi
# sample books: the text read differs from the normal-size page no more than reading
# that page at 290 instead of 300 dpi does.
MAX_OCR_PIXELS = 170_000_000    # under Pillow's 178,956,970 limit; A4 at 300 dpi is 8.7 million
MAX_OCR_SIDE = 32_767           # Tesseract refuses a wider or taller image
BIG_PAGE_PIXELS = 40_000_000    # a huge page that is not a scan (vector print) gets this many
LOW_RES_SCAN_SIDE = 1_400       # a scan whose shorter side has fewer pixels is drawn 2x


@dataclass
class PageText:
    page: int            # 1-based page number as printed by the PDF viewer
    source: str          # "text" or "ocr"
    confidence: float    # OCR mean word confidence (0-100); 100 for a good text layer
    text: str


def _indic_ratio(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    indic = sum(1 for c in letters if 0x0900 <= ord(c) <= 0x0AFF)
    return indic / len(letters)


def _broken_ratio(text: str) -> float:
    """Share of letters that are Latin-extended / private-use glyph codes. These appear
    when a PDF's text layer was built from glyphs instead of Unicode (broken conjuncts
    and matras), so the page looks right but copies out wrong."""
    def is_bad(c):
        cp = ord(c)
        return (0x00C0 <= cp <= 0x02FF or 0xE000 <= cp <= 0xF8FF or cp == 0xFFFD
                or (cp < 32 and c not in "\n\t\r"))
    letters = [c for c in text if c.isalpha() or is_bad(c)]
    if not letters:
        return 1.0
    bad = sum(1 for c in letters if is_bad(c))
    return bad / len(letters)


def _text_layer_is_usable(text: str, cfg) -> bool:
    return (len(text.strip()) >= cfg["min_text_chars"]
            and _indic_ratio(text) >= cfg["min_indic_ratio"]
            and _broken_ratio(text) <= cfg["max_broken_ratio"])


# ---------------------------------------------------------------- OCR engines
def _share_cores(workers: int):
    """Linux and Windows builds of Tesseract use OpenMP, and every process grabs all cores.
    With several OCR jobs at once they fight each other and a run gets 2-3x slower than
    one job alone. Give each Tesseract process its share of the cores instead."""
    if not _USER_OMP_LIMIT:
        os.environ["OMP_THREAD_LIMIT"] = str(max(1, (os.cpu_count() or 1) // workers))


def _ocr_tesseract(png_bytes: bytes, cfg) -> tuple:
    import pytesseract
    from PIL import Image

    data = pytesseract.image_to_data(
        Image.open(io.BytesIO(png_bytes)), lang=cfg["tesseract_langs"],
        output_type=pytesseract.Output.DICT)
    lines, confs = {}, []
    for i, word in enumerate(data["text"]):
        if not word.strip():
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines.setdefault(key, []).append(word)
        conf = float(data["conf"][i])
        if conf >= 0:
            confs.append(conf)
    text = "\n".join(" ".join(ws) for _, ws in sorted(lines.items()))
    return text, (sum(confs) / len(confs) if confs else 0.0)


def _ocr_google_vision(png_bytes: bytes, cfg) -> tuple:
    """Optional engine. Needs `pip install google-cloud-vision` and
    GOOGLE_APPLICATION_CREDENTIALS pointing to a service-account key."""
    from google.cloud import vision

    client = vision.ImageAnnotatorClient()
    resp = client.document_text_detection(
        image=vision.Image(content=png_bytes),
        image_context={"language_hints": cfg.get("google_language_hints", ["hi", "gu", "sa"])})
    if resp.error.message:
        raise RuntimeError(resp.error.message)
    ann = resp.full_text_annotation
    confs = [p.confidence * 100 for pg in ann.pages for b in pg.blocks for p in b.paragraphs]
    return ann.text, (sum(confs) / len(confs) if confs else 0.0)


_ENGINES = {"tesseract": _ocr_tesseract, "google_vision": _ocr_google_vision}


def _scan_dpi(page) -> float:
    """dpi that draws the page's main scan with its own pixels (twice that for a
    low-resolution scan), or 0 when no image covers most of the page."""
    area = page.rect.width * page.rect.height
    best, best_area = 0.0, 0.0
    for im in page.get_image_info():
        x0, y0, x1, y1 = im["bbox"]
        a = (x1 - x0) * (y1 - y0)
        if a > best_area and x1 > x0 and y1 > y0:
            best_area = a
            best = max(im["width"] / ((x1 - x0) / 72), im["height"] / ((y1 - y0) / 72))
            if min(im["width"], im["height"]) < LOW_RES_SCAN_SIDE:
                best *= 2
    return best if best_area >= 0.5 * area else 0.0


def ocr_dpi_for(page, cfg) -> float:
    """cfg's ocr_dpi, unless the page would then be too big to OCR. Such a page is drawn
    at its scan's resolution (see _scan_dpi; BIG_PAGE_PIXELS when it is not a scan),
    within MAX_OCR_PIXELS and MAX_OCR_SIDE. Not rounded: drawing a scan even a little
    bigger or smaller than its own pixels changes what Tesseract reads."""
    dpi = int(cfg["ocr_dpi"])
    w, h = page.rect.width / 72, page.rect.height / 72          # inches
    if w <= 0 or h <= 0:
        return dpi
    fits = min((MAX_OCR_PIXELS / (w * h)) ** 0.5, MAX_OCR_SIDE / max(w, h))
    if dpi <= fits:
        return dpi
    scan = _scan_dpi(page) or (BIG_PAGE_PIXELS / (w * h)) ** 0.5
    return max(1.0, min(dpi, fits * 0.999, scan))


def render_for_ocr(page, cfg, **kw) -> tuple:
    """(png bytes, dpi used) of one page, ready for OCR. A page of more than
    BIG_PAGE_PIXELS is drawn in grey to save memory: Tesseract turns it grey anyway."""
    dpi = ocr_dpi_for(page, cfg)
    if dpi == int(cfg["ocr_dpi"]):                       # every page that fits: as always
        return page.get_pixmap(dpi=int(dpi), **kw).tobytes("png"), dpi
    zoom = pymupdf.Matrix(dpi / 72, dpi / 72)
    if page.rect.width * page.rect.height * (dpi / 72) ** 2 > BIG_PAGE_PIXELS:
        kw.setdefault("colorspace", pymupdf.csGRAY)
    return page.get_pixmap(matrix=zoom, **kw).tobytes("png"), dpi


def _ocr_png(png: bytes, page_no: int, cfg) -> PageText:
    try:
        text, conf = _ENGINES[cfg["ocr_engine"]](png, cfg)
    except Exception as e:  # noqa: BLE001 - one bad page must not stop a book
        log.warning("OCR failed on page %d: %s", page_no, e)
        text, conf = "", 0.0
    return PageText(page_no, "ocr", round(conf, 1), text)


# ---------------------------------------------------------------- cache
def _cache_path(pdf_path: str, cfg) -> str:
    st = os.stat(pdf_path)
    ident = f"{os.path.abspath(pdf_path)}|{st.st_size}|{int(st.st_mtime)}|" \
            f"{cfg['ocr_engine']}|{cfg['tesseract_langs']}|{cfg['ocr_dpi']}|" \
            f"{cfg['force_ocr']}|{CACHE_VERSION}"
    digest = hashlib.sha1(ident.encode()).hexdigest()[:16]
    os.makedirs(cfg["cache_dir"], exist_ok=True)
    return os.path.join(cfg["cache_dir"], f"{digest}.jsonl")


def _read_cache(path: str, page_count: int) -> dict:
    done = {}
    if not os.path.exists(path):
        return done
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                p = PageText(**json.loads(line))
            except (ValueError, TypeError):
                continue          # a half-written last line after a crash
            if 1 <= p.page <= page_count:
                done[p.page] = p
    return done


def page_count(pdf_path: str) -> int:
    try:
        with pymupdf.open(pdf_path) as doc:
            return doc.page_count
    except Exception:  # noqa: BLE001 - unreadable files are reported later
        return 0


def extract_book(pdf_path: str, cfg, on_page=None, checkpoint=None, on_text=None) -> list:
    """Return PageText for every page of the book.

    on_page(done, total, source) is called after each page; on_text(page_text) hands over
    each page's text as soon as it is read (cached pages first); checkpoint() is called
    between pages and may block (pause) or raise (cancel)."""
    checkpoint = checkpoint or (lambda: None)
    cache_file = _cache_path(pdf_path, cfg)
    workers = max(1, int(cfg["ocr_workers"]))
    _share_cores(workers)
    force_ocr = cfg.get("force_ocr", False)

    with pymupdf.open(pdf_path) as doc:
        total = doc.page_count
        done = _read_cache(cache_file, total)
        if on_text:
            for p in sorted(done):
                on_text(done[p])
        if on_page and done:
            on_page(len(done), total, "cache")
        todo = [i for i in range(total) if i + 1 not in done]
        if not todo:
            return [done[i] for i in sorted(done)]

        pool = ThreadPoolExecutor(max_workers=workers)
        pending = deque()
        try:
            with open(cache_file, "a", encoding="utf-8") as cache:
                def record(pt):
                    done[pt.page] = pt
                    cache.write(json.dumps(asdict(pt), ensure_ascii=False) + "\n")
                    cache.flush()
                    if on_text:
                        on_text(pt)
                    if on_page:
                        on_page(len(done), total, pt.source)

                for i in todo:
                    checkpoint()
                    page = doc[i]
                    text = "" if force_ocr else page.get_text()
                    if not force_ocr and _text_layer_is_usable(text, cfg):
                        record(PageText(i + 1, "text", 100.0, text))
                    elif not text.strip() and not page.get_images() and not page.get_drawings():
                        record(PageText(i + 1, "text", 100.0, ""))   # truly blank page
                    else:
                        try:
                            png, _ = render_for_ocr(page, cfg)
                        except Exception as e:  # noqa: BLE001 - one bad page must not stop a book
                            log.warning("OCR failed on page %d: %s", i + 1, e)
                            record(PageText(i + 1, "ocr", 0.0, ""))
                            continue
                        pending.append(pool.submit(_ocr_png, png, i + 1, cfg))
                    # keep only a few rendered pages in memory
                    while pending and (pending[0].done() or len(pending) >= workers * 2):
                        record(pending.popleft().result())
                while pending:
                    checkpoint()
                    record(pending.popleft().result())
        finally:
            pool.shutdown(wait=True, cancel_futures=True)
    return [done[i] for i in sorted(done)]
