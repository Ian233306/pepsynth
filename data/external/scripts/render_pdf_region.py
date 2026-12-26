"""Render a page region of a (scanned) patent PDF to PNG for zoomed visual review.

Usage:
  python render_pdf_region.py PDF PAGE OUT.png [ZOOM] [X0 Y0 X1 Y1]

- PAGE is 1-based.
- ZOOM: scale factor vs 72 dpi (default 3.0 = 216 dpi).
- X0 Y0 X1 Y1: crop rect in top-origin PDF points (optional).
Prints rendered pixel size. Pure visual aid; no OCR.
"""
import sys

import pymupdf


def main() -> None:
    pdf, page_no, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    zoom = float(sys.argv[4]) if len(sys.argv) > 4 else 3.0
    doc = pymupdf.open(pdf)
    page = doc[page_no - 1]
    mat = pymupdf.Matrix(zoom, zoom)
    if len(sys.argv) >= 9:
        x0, y0, x1, y1 = (float(v) for v in sys.argv[5:9])
        rect = pymupdf.Rect(x0, y0, x1, y1)
        pix = page.get_pixmap(matrix=mat, clip=rect)
    else:
        pix = page.get_pixmap(matrix=mat)
    pix.save(out)
    print(f"saved {out} {pix.width}x{pix.height} (page {page_no}, zoom {zoom})")


if __name__ == "__main__":
    main()
