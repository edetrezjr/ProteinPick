#!/usr/bin/env python3
"""Render the limited, editable report HTML at 12 pt. Requires ReportLab."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
SIZE = 12
BODY = ParagraphStyle("body", fontName="Times-Roman", fontSize=SIZE, leading=14.4,
                      spaceAfter=6, alignment=TA_LEFT, splitLongWords=True)
HEADING = ParagraphStyle("heading", parent=BODY, fontName="Times-Bold", spaceBefore=6)


def inner_html(element):
    content = ET.tostring(element, encoding="unicode", method="html")
    return re.sub(r"^<[^>]+>|</[^>]+>\s*$", "", content)


def footer(canvas, document):
    canvas.setFont("Times-Roman", SIZE)
    canvas.drawCentredString(letter[0] / 2, 30, str(document.page))


def main():
    root = ET.parse(ROOT / "docs/report_source.html").getroot()
    story = []
    sections = root.findall("./body/section")
    for index, section in enumerate(sections):
        if index:
            story.append(PageBreak())
        for element in section:
            if element.tag in ("p", "h1", "h2"):
                story.append(Paragraph(inner_html(element), BODY if element.tag == "p" else HEADING))
            elif element.tag == "table":
                rows = [[Paragraph(inner_html(cell), HEADING if cell.tag == "th" else BODY)
                         for cell in row] for row in element.findall("tr")]
                table = Table(rows, colWidths=[82, 139, 139, 132], hAlign="LEFT")
                table.setStyle(TableStyle([
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]))
                story.append(table)
            else:
                raise ValueError("Unsupported report element: " + element.tag)
    output = ROOT / "docs/report.pdf"
    document = SimpleDocTemplate(str(output), pagesize=letter, leftMargin=54, rightMargin=54,
                                 topMargin=54, bottomMargin=54,
                                 title="ProteinPick — Finding Foods with More Protein per Calorie",
                                 author="Edwin Detrez", pageCompression=1)
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    print(output)


if __name__ == "__main__":
    main()
