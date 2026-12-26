"""Render a contact sheet of every N-th page of a (scanned) patent PDF.

Usage:
  python render_contact_sheet.py PDF OUT.png START END STEP [ZOOM] [COLS]

- Pages are 1-based physical pages; a thumbnail of page P is included when
  (P - START) % STEP == 0, for START <= P <= END.
- ZOOM: scale vs 72 dpi (default 0.55). COLS: grid columns (default 4).
- Each cell is labeled with its physical page number in red.
Pure visual aid for locating section boundaries; no OCR.
"""
import sys

import pymupdf
from PIL import Image, ImageDraw


def main() -> None:
    pdf, out = sys.argv[1], sys.argv[2]
    start, end, step = int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    zoom = float(sys.argv[6]) if len(sys.argv) > 6 else 0.55
    cols = int(sys.argv[7]) if len(sys.argv) > 7 else 4

    doc = pymupdf.open(pdf)
    mat = pymupdf.Matrix(zoom, zoom)
    thumbs = []
    for p in range(start, end + 1, step):
        if p > doc.page_count:
            break
        pix = doc[p - 1].get_pixmap(matrix=mat)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        draw = ImageDraw.Draw(img)
        label = str(p)
        draw.rectangle([4, 4, 4 + 14 * len(label) + 8, 30], fill=(255, 255, 255))
        draw.text((8, 8), label, fill=(255, 0, 0))
        thumbs.append(img)

    if not thumbs:
        print("no pages")
        return
    w, h = thumbs[0].size
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * h), (200, 200, 200))
    for i, img in enumerate(thumbs):
        sheet.paste(img, ((i % cols) * w, (i // cols) * h))
    sheet.save(out)
    print(f"sheet saved {sheet.size} ({len(thumbs)} thumbs, pages {start}-{end} step {step})")


if __name__ == "__main__":
    main()
