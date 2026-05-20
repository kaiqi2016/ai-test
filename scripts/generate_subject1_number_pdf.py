#!/usr/bin/env python3
"""Generate the 科目一数字速记 PDF from the Markdown source."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "china-driving-subject1-number-cheatsheet.md"
OUTPUT = ROOT / "docs" / "china-driving-subject1-number-cheatsheet.pdf"

FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
)


def register_font() -> str:
    for font_path in FONT_CANDIDATES:
        if Path(font_path).exists():
            pdfmetrics.registerFont(TTFont("CJK", font_path))
            return "CJK"
    raise FileNotFoundError("未找到可用于生成中文 PDF 的字体")


def xml_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def inline_markdown(text: str) -> str:
    text = xml_escape(text.strip())
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`(.+?)`", r"<font name='CJK'>\1</font>", text)
    return text


def is_table_line(line: str) -> bool:
    stripped = line.strip()
    return stripped.startswith("|") and stripped.endswith("|")


def parse_table(lines: list[str]) -> tuple[list[str], list[list[str]]]:
    rows = []
    for line in lines:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
            continue
        rows.append(cells)
    if not rows:
        return [], []
    return rows[0], rows[1:]


def column_widths(headers: list[str], body: list[list[str]], available_width: float) -> list[float]:
    column_count = len(headers)
    weights = [max(4, len(headers[idx])) for idx in range(column_count)]
    for row in body:
        for idx, cell in enumerate(row[:column_count]):
            weights[idx] = max(weights[idx], min(24, len(cell)))
    total = sum(weights) or column_count
    raw_widths = [available_width * weight / total for weight in weights]
    min_width = 22 * mm
    overflow = sum(max(0, min_width - width) for width in raw_widths)
    if overflow:
        adjustable = [max(0, width - min_width) for width in raw_widths]
        adjustable_total = sum(adjustable)
        if adjustable_total:
            raw_widths = [
                max(min_width, width - overflow * adj / adjustable_total)
                for width, adj in zip(raw_widths, adjustable)
            ]
    return raw_widths


def build_table(
    table_lines: list[str],
    styles: dict[str, ParagraphStyle],
    available_width: float,
) -> Table | None:
    headers, body = parse_table(table_lines)
    if not headers:
        return None
    column_count = len(headers)
    normalized_body = [
        row + [""] * (column_count - len(row))
        for row in body
    ]
    data = [
        [Paragraph(f"<b>{inline_markdown(cell)}</b>", styles["table_header"]) for cell in headers],
        *[
            [Paragraph(inline_markdown(cell), styles["table_cell"]) for cell in row[:column_count]]
            for row in normalized_body
        ],
    ]
    table = Table(
        data,
        colWidths=column_widths(headers, normalized_body, available_width),
        hAlign="LEFT",
        repeatRows=1,
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E79")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#B8C7D9")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F8FBFF")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F7FB")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def make_styles(font_name: str) -> dict[str, ParagraphStyle]:
    sample = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "TitleCJK",
            parent=sample["Title"],
            fontName=font_name,
            fontSize=22,
            leading=28,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#12395B"),
            spaceAfter=10,
        ),
        "h2": ParagraphStyle(
            "Heading2CJK",
            parent=sample["Heading2"],
            fontName=font_name,
            fontSize=14,
            leading=18,
            textColor=colors.HexColor("#1F4E79"),
            spaceBefore=8,
            spaceAfter=6,
        ),
        "h3": ParagraphStyle(
            "Heading3CJK",
            parent=sample["Heading3"],
            fontName=font_name,
            fontSize=11.5,
            leading=15,
            textColor=colors.HexColor("#355C7D"),
            spaceBefore=6,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "BodyCJK",
            parent=sample["BodyText"],
            fontName=font_name,
            fontSize=9.5,
            leading=14,
            alignment=TA_LEFT,
            spaceAfter=4,
        ),
        "bullet": ParagraphStyle(
            "BulletCJK",
            parent=sample["BodyText"],
            fontName=font_name,
            fontSize=9.5,
            leading=14,
            leftIndent=8,
            spaceAfter=2,
        ),
        "table_cell": ParagraphStyle(
            "TableCellCJK",
            parent=sample["BodyText"],
            fontName=font_name,
            fontSize=7.8,
            leading=10.5,
            wordWrap="CJK",
        ),
        "table_header": ParagraphStyle(
            "TableHeaderCJK",
            parent=sample["BodyText"],
            fontName=font_name,
            fontSize=8,
            leading=10.5,
            textColor=colors.white,
            wordWrap="CJK",
        ),
        "footer": ParagraphStyle(
            "FooterCJK",
            parent=sample["BodyText"],
            fontName=font_name,
            fontSize=7.5,
            leading=9,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#666666"),
        ),
    }


def flush_bullets(story: list, bullet_items: list[str], styles: dict[str, ParagraphStyle]) -> None:
    if not bullet_items:
        return
    story.append(
        ListFlowable(
            [
                ListItem(Paragraph(inline_markdown(item), styles["bullet"]))
                for item in bullet_items
            ],
            bulletType="bullet",
            leftIndent=14,
            bulletFontName="CJK",
            bulletFontSize=8,
        )
    )
    story.append(Spacer(1, 3))
    bullet_items.clear()


def build_story(markdown: str, styles: dict[str, ParagraphStyle], available_width: float) -> list:
    story = []
    lines = markdown.splitlines()
    idx = 0
    bullet_items: list[str] = []
    while idx < len(lines):
        line = lines[idx]
        stripped = line.strip()
        if not stripped:
            flush_bullets(story, bullet_items, styles)
            story.append(Spacer(1, 3))
            idx += 1
            continue
        if is_table_line(line):
            flush_bullets(story, bullet_items, styles)
            table_lines = []
            while idx < len(lines) and is_table_line(lines[idx]):
                table_lines.append(lines[idx])
                idx += 1
            table = build_table(table_lines, styles, available_width)
            if table:
                story.append(table)
                story.append(Spacer(1, 7))
            continue
        if stripped.startswith("- "):
            bullet_items.append(stripped[2:])
            idx += 1
            continue
        flush_bullets(story, bullet_items, styles)
        if stripped.startswith("# "):
            story.append(Paragraph(inline_markdown(stripped[2:]), styles["title"]))
        elif stripped.startswith("## "):
            if story:
                story.append(Spacer(1, 4))
            story.append(Paragraph(inline_markdown(stripped[3:]), styles["h2"]))
        elif stripped.startswith("### "):
            story.append(Paragraph(inline_markdown(stripped[4:]), styles["h3"]))
        elif stripped == "---":
            story.append(PageBreak())
        else:
            story.append(Paragraph(inline_markdown(stripped), styles["body"]))
        idx += 1
    flush_bullets(story, bullet_items, styles)
    return story


def add_page_number(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("CJK", 7.5)
    canvas.setFillColor(colors.HexColor("#666666"))
    text = f"中国驾照科目一数字速记表  |  第 {doc.page} 页"
    canvas.drawCentredString(A4[0] / 2, 10 * mm, text)
    canvas.restoreState()


def main() -> int:
    if not SOURCE.exists():
        print(f"Source not found: {SOURCE}", file=sys.stderr)
        return 1
    font_name = register_font()
    styles = make_styles(font_name)
    doc = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title="中国驾照科目一数字速记表",
        author="Cursor",
    )
    story = build_story(SOURCE.read_text(encoding="utf-8"), styles, doc.width)
    doc.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)
    print(f"Generated {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
