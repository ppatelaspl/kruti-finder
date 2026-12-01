# Gatha Lines: random pages from all the sample books (2026-12-01)

`pick_pages.py` chose up to three 8-page sections per PDF (fixed seed, at least 3 pages away
from every labelled page): 1,360 pages from 58 of the 59 PDFs. One PDF had no unused section.
`labels.txt` holds, for 2 pages per PDF, every group's first gatha that starts there (S) and
last gatha that ends there (E), read from the page images by the AI that wrote the rules, not
checked by an expert. `?` = unclear from two pages, not scored. The labels and scoring rules
were locked (`lock.txt`) before the gatha rules ran on these pages.

Usage: `python score_blind.py CODE_DIR LAYOUT_CACHE_DIR OUT.json` (`CODE_DIR` = the project folder)

| | First gathas | Last gathas | Pages that should give no rows: clean |
|---|---|---|---|
| v1.1.0 rules, same OCR | 84/138 (61%) | 52/126 (41%) | 7/9 |
| **First run, code frozen (the fair score)** | **93/138 (67%)** | **70/126 (56%)** | 7/9 |
| After fixes made from these pages (not a fair score) | 95/138 (69%) | 78/126 (62%) | 7/9 |

In the first run, 37 of the 132 rows starting on those pages did not match a labelled start.
Rows that did, by confidence: High 16/18, Medium 28/37, Low 51/77. First gatha only: it does not
check the last one. The books were used for tuning before (other pages), so a new book can score
lower. These pages have now been used for fixes: a new fair test needs other pages or books.
