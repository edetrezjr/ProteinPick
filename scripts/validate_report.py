#!/usr/bin/env python3
"""Check the generated report's pages, font sizes and text bounds using PyMuPDF."""
import argparse
import hashlib
import json
from pathlib import Path
import pymupdf as fitz

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render-dir", type=Path, help="Optionally render every page for visual inspection")
    args = parser.parse_args()
    path = ROOT / "docs/report.pdf"
    document = fitz.open(path)
    errors = []
    sizes = set()
    pages = []
    if not 1 <= len(document) <= 5:
        errors.append(f"Page count {len(document)} exceeds the five-page limit")
    for index, page in enumerate(document):
        spans = [span for block in page.get_text("dict")["blocks"] if "lines" in block
                 for line in block["lines"] for span in line["spans"] if span["text"].strip()]
        for span in spans:
            sizes.add(round(span["size"], 3))
            if abs(span["size"] - 12) > 0.01:
                errors.append(f"Page {index + 1} contains non-12-point text")
            x0, y0, x1, y1 = span["bbox"]
            if x0 < 53 or x1 > page.rect.width - 53 or y0 < 45 or y1 > page.rect.height - 15:
                errors.append(f"Page {index + 1} has text outside readable bounds: {span['text']}")
        pages.append(dict(page=index + 1, text_spans=len(spans), text_characters=len(page.get_text())))
        if not spans:
            errors.append(f"Blank page {index + 1}")
        if args.render_dir:
            args.render_dir.mkdir(parents=True, exist_ok=True)
            page.get_pixmap(matrix=fitz.Matrix(1.3, 1.3)).save(args.render_dir / f"page-{index + 1}.png")
    result = dict(status="PASS" if not errors else "FAIL", page_count=len(document),
                  font_sizes_pt=sorted(sizes), page_size="US Letter", margins_inches=0.75,
                  pdf_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                  source_sha256=hashlib.sha256((ROOT / "docs/report_source.html").read_bytes()).hexdigest(),
                  pages=pages, errors=errors,
                  visual_inspection="See docs/submission_checklist.md; automated bounds do not replace a visual check")
    (ROOT / "docs/report_validation.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    raise SystemExit(bool(errors))


if __name__ == "__main__":
    main()
