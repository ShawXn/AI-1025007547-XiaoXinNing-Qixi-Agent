from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "report" / "design_report.md"
OUTPUT = ROOT / "report" / "人工智能原理与应用_1025007547_肖芯柠_企析经营问数决策智能体设计与实现.docx"


def font(run, name: str, size: float | None = None, bold: bool | None = None) -> None:
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.color.rgb = RGBColor(0, 0, 0)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold


def clean(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"\1", text).replace("`", "")


def main() -> None:
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.85)
    section.bottom_margin = Inches(0.8)
    section.left_margin = Inches(0.9)
    section.right_margin = Inches(0.85)
    normal = document.styles["Normal"]
    normal.font.name = "宋体"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    normal.font.size = Pt(11)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(4)

    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    in_header = True
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# "):
            paragraph = document.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_before = Pt(36)
            paragraph.paragraph_format.space_after = Pt(24)
            font(paragraph.add_run(line[2:]), "黑体", 22, True)
            continue
        if line.startswith("## "):
            in_header = False
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.space_before = Pt(16)
            paragraph.paragraph_format.space_after = Pt(8)
            paragraph.paragraph_format.keep_with_next = True
            font(paragraph.add_run(line[3:]), "黑体", 16, True)
            continue
        if line.startswith("### "):
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.space_before = Pt(9)
            paragraph.paragraph_format.keep_with_next = True
            font(paragraph.add_run(line[4:]), "黑体", 12.5, True)
            continue
        image = re.match(r"!\[(.+?)\]\((.+?)\)", line)
        if image:
            caption, relative = image.groups()
            path = (ROOT / "report" / relative).resolve()
            paragraph = document.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.add_run().add_picture(str(path), width=Inches(6.25 if "mobile" not in path.name else 2.9))
            cap = document.add_paragraph()
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            font(cap.add_run(caption), "宋体", 9)
            continue
        paragraph = document.add_paragraph()
        if in_header:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_after = Pt(5)
            font(paragraph.add_run(clean(line)), "宋体", 11.5)
        else:
            paragraph.paragraph_format.first_line_indent = Pt(22)
            font(paragraph.add_run(clean(line)), "宋体", 11)

    document.core_properties.title = "企析经营问数决策智能体设计与实现"
    document.core_properties.author = "肖芯柠"
    document.core_properties.subject = "人工智能原理与应用课程大作业"
    document.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
