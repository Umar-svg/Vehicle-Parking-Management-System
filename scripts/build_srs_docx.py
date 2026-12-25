"""
Build professionally formatted university-submission DOCX:
  docs/Vehicle_Parking_Management_System_SRS_v0.4.docx
from docs/SRS_v0.4_Synchronized.md and docs/diagrams/*.png.
"""
from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
MD_PATH = ROOT / "docs" / "SRS_v0.4_Synchronized.md"
DOCS_DIR = ROOT / "docs"
OUT_DOCX = DOCS_DIR / "Vehicle_Parking_Management_System_SRS_v0.4.docx"

TEAL_DARK = RGBColor(0x14, 0x2E, 0x30)
TEAL_ACCENT = RGBColor(0x00, 0x69, 0x53)
MUTED = RGBColor(0x47, 0x55, 0x69)
BODY_TEXT = RGBColor(0x1E, 0x29, 0x3B)


def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, color="CBD5E1") -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def add_page_number_field(paragraph) -> None:
    run = paragraph.add_run("Page ")
    run.font.size = Pt(9)
    run.font.color.rgb = MUTED

    for field_name, suffix in (("PAGE", " of "), ("NUMPAGES", "")):
        r = paragraph.add_run()
        r.font.size = Pt(9)
        r.font.color.rgb = MUTED
        fld_begin = OxmlElement("w:fldChar")
        fld_begin.set(qn("w:fldCharType"), "begin")
        instr = OxmlElement("w:instrText")
        instr.set(qn("xml:space"), "preserve")
        instr.text = f" {field_name} "
        fld_sep = OxmlElement("w:fldChar")
        fld_sep.set(qn("w:fldCharType"), "separate")
        fld_end = OxmlElement("w:fldChar")
        fld_end.set(qn("w:fldCharType"), "end")
        r._r.append(fld_begin)
        r._r.append(instr)
        r._r.append(fld_sep)
        r._r.append(fld_end)
        if suffix:
            s = paragraph.add_run(suffix)
            s.font.size = Pt(9)
            s.font.color.rgb = MUTED


def add_inline_formatted(
    paragraph,
    text: str,
    base_size=10.5,
    base_color=BODY_TEXT,
    italic_default=False,
    bold_default=False,
) -> None:
    """Parse **bold**, *italic*, and `code` spans cleanly (including `code` inside **bold**)."""
    pattern = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)")
    pos = 0
    for match in pattern.finditer(text):
        if match.start() > pos:
            r = paragraph.add_run(text[pos : match.start()])
            r.font.size = Pt(base_size)
            r.font.color.rgb = base_color
            r.italic = italic_default
            r.bold = bold_default
        token = match.group(0)
        if token.startswith("**") and token.endswith("**"):
            inner = token[2:-2]
            if "`" in inner:
                add_inline_formatted(
                    paragraph,
                    inner,
                    base_size=base_size,
                    base_color=TEAL_DARK,
                    italic_default=italic_default,
                    bold_default=True,
                )
            else:
                r = paragraph.add_run(inner)
                r.bold = True
                r.font.size = Pt(base_size)
                r.font.color.rgb = TEAL_DARK
                r.italic = italic_default
        elif token.startswith("`") and token.endswith("`"):
            r = paragraph.add_run(token[1:-1])
            r.font.name = "Consolas"
            r.font.size = Pt(base_size - 1)
            r.font.color.rgb = TEAL_ACCENT
            r.bold = bold_default
        elif token.startswith("*") and token.endswith("*"):
            r = paragraph.add_run(token[1:-1])
            r.italic = True
            r.font.size = Pt(base_size)
            r.font.color.rgb = base_color
            r.bold = bold_default
        pos = match.end()
    if pos < len(text):
        r = paragraph.add_run(text[pos:])
        r.font.size = Pt(base_size)
        r.font.color.rgb = base_color
        r.italic = italic_default
        r.bold = bold_default


def add_styled_table(doc: Document, headers: list[str], rows: list[list[str]]) -> None:
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    set_table_borders(table)

    # Header row
    hdr_row = table.rows[0]
    trPr = hdr_row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    for idx, text in enumerate(headers):
        cell = hdr_row.cells[idx]
        set_cell_shading(cell, "142E30")
        set_cell_margins(cell, top=90, bottom=90, left=100, right=100)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(text.strip())
        r.bold = True
        r.font.size = Pt(9.5)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    # Data rows
    for r_idx, row_vals in enumerate(rows):
        row = table.rows[r_idx + 1]
        row_trPr = row._tr.get_or_add_trPr()
        row_trPr.append(OxmlElement("w:cantSplit"))
        bg = "F8FAFC" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx in range(len(headers)):
            val = row_vals[c_idx].strip() if c_idx < len(row_vals) else ""
            cell = row.cells[c_idx]
            set_cell_shading(cell, bg)
            set_cell_margins(cell, top=70, bottom=70, left=100, right=100)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            add_inline_formatted(p, val, base_size=9.2)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(6)


def add_callout(doc: Document, text: str) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    set_cell_shading(cell, "FEF3C7")
    set_cell_margins(cell, top=110, bottom=110, left=160, right=140)
    tcPr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="4" w:space="0" w:color="D97706"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="D97706"/>'
        '<w:left w:val="single" w:sz="24" w:space="0" w:color="B45309"/>'
        '<w:right w:val="single" w:sz="4" w:space="0" w:color="D97706"/>'
        "</w:tcBorders>"
    )
    tcPr.append(borders)
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    add_inline_formatted(p, text, base_size=9.8)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(6)


def build_cover_page(doc: Document) -> None:
    # Top accent band via 1x1 table
    band = doc.add_table(rows=1, cols=1)
    band.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = band.cell(0, 0)
    set_cell_shading(cell, "006953")
    set_cell_margins(cell, top=180, bottom=180, left=220, right=220)
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    r1 = p.add_run("SOFTWARE REQUIREMENTS SPECIFICATION (SRS)")
    r1.bold = True
    r1.font.size = Pt(11)
    r1.font.color.rgb = RGBColor(0xD1, 0xFA, 0xE5)

    p2 = cell.add_paragraph()
    p2.paragraph_format.space_before = Pt(0)
    p2.paragraph_format.space_after = Pt(4)
    r2 = p2.add_run("Vehicle Parking Management System (VPMS)")
    r2.bold = True
    r2.font.size = Pt(24)
    r2.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    p3 = cell.add_paragraph()
    p3.paragraph_format.space_before = Pt(0)
    p3.paragraph_format.space_after = Pt(0)
    r3 = p3.add_run("Version 0.4 — Synchronized & Plain-English Edition")
    r3.font.size = Pt(13)
    r3.font.color.rgb = RGBColor(0xE2, 0xF3, 0xEB)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(18)

    intro = doc.add_paragraph()
    intro.paragraph_format.space_after = Pt(14)
    r = intro.add_run(
        "Complete, plain-English Software Requirements Specification fully synchronized with the implemented "
        "React + FastAPI + MySQL 8.0 Vehicle Parking Management System, 14-table InnoDB schema, dedicated "
        "Parking Attendant Dashboard and Profile module, 12 verified engineering diagrams, and executed test evidence."
    )
    r.font.size = Pt(11)
    r.font.color.rgb = BODY_TEXT

    meta_rows = [
        ["Document Version", "0.4 (Synchronized with Implemented Software)"],
        ["Date", "2026-12-25"],
        ["Course", "Software Requirements Engineering (SRE) — End-Semester Project"],
        ["Baseline Preserved", "Vehicle_Parking_Management_System_SRS_Semester_Project.docx (Version 0.3 — Untouched)"],
        ["Jira Project Key", "VPMS (FR-01–FR-40: VPMS-1–40; NFR-01–NFR-08: VPMS-41–48; IR-01–IR-06: VPMS-49–54; Governance: VPMS-55–56)"],
        ["Zephyr Test Cycle", "VPMS-R1 (54 SRS Test Cases: TC-01 through TC-54)"],
        ["Technology Stack", "React 19 + TypeScript + Vite 6 · FastAPI + SQLAlchemy 2 + Alembic · MySQL 8.0 InnoDB"],
        ["Diagrams Included", "12 Synchronized Figures (Context, Use Cases, Architecture, 14-Table ERD, DFD, 3 Role Activities, 3 Workflows, 3 State Machines)"],
    ]
    add_styled_table(doc, ["Document Attribute", "Details"], meta_rows)

    note = doc.add_paragraph()
    note.paragraph_format.space_before = Pt(16)
    add_inline_formatted(
        note,
        "**Integrity Statement:** All requirements in Sections 1–15 reflect implemented behavior verified against "
        "source code and MySQL schema. Proposed additions (`NFR-09`, `NFR-10`, `NFR-11`) are segregated in "
        "**Appendix A: Proposed Additions — Pending Approval**.",
        base_size=9.8,
        base_color=MUTED,
    )
    doc.add_page_break()


def main() -> None:
    doc = Document()

    # Page setup: Letter with clean 0.75" margins
    for sec in doc.sections:
        sec.page_width = Inches(8.5)
        sec.page_height = Inches(11.0)
        sec.top_margin = Inches(0.66)
        sec.bottom_margin = Inches(0.66)
        sec.left_margin = Inches(0.75)
        sec.right_margin = Inches(0.75)
        sec.different_first_page_header_footer = True

        hdr = sec.header.paragraphs[0]
        hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        hr = hdr.add_run("Vehicle Parking Management System (VPMS) — SRS v0.4 (Synchronized)")
        hr.font.size = Pt(8.5)
        hr.font.color.rgb = MUTED

        ftr = sec.footer.paragraphs[0]
        ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_page_number_field(ftr)

    # Default style
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = BODY_TEXT

    build_cover_page(doc)

    lines = MD_PATH.read_text(encoding="utf-8").splitlines()
    i = 0
    # Skip top title/metadata block already rendered on cover page until first "## "
    while i < len(lines) and not lines[i].startswith("## "):
        i += 1

    while i < len(lines):
        line = lines[i].rstrip()

        if not line or line == "---":
            i += 1
            continue

        # Headings
        if line.startswith("## "):
            text = line[3:].strip()
            if text.startswith("Appendix A"):
                doc.add_page_break()
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(14)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.keep_with_next = True
            # Subtle bottom border under H2
            pPr = p._p.get_or_add_pPr()
            pBdr = parse_xml(
                f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="8" w:space="3" w:color="006953"/></w:pBdr>'
            )
            pPr.append(pBdr)
            r = p.add_run(text)
            r.bold = True
            r.font.size = Pt(14.5)
            r.font.color.rgb = TEAL_DARK
            i += 1
            continue

        if line.startswith("### "):
            text = line[4:].strip().replace("`", "")
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(9)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(text)
            r.bold = True
            r.font.size = Pt(11.6)
            r.font.color.rgb = TEAL_ACCENT
            i += 1
            continue

        # Blockquote callout
        if line.startswith("> "):
            quote_lines = []
            while i < len(lines) and lines[i].startswith("> "):
                quote_lines.append(lines[i][2:].strip())
                i += 1
            add_callout(doc, " ".join(quote_lines))
            continue

        # Markdown image + optional italic caption on next line
        img_match = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", line)
        if img_match:
            alt_text, rel_path = img_match.group(1), img_match.group(2)
            img_file = DOCS_DIR / rel_path
            if img_file.exists():
                p_img = doc.add_paragraph()
                p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_img.paragraph_format.space_before = Pt(8)
                p_img.paragraph_format.space_after = Pt(3)
                p_img.paragraph_format.keep_with_next = True
                run_img = p_img.add_run()
                run_img.add_picture(str(img_file), width=Inches(6.6))
            i += 1
            if i < len(lines) and lines[i].startswith("*") and lines[i].endswith("*"):
                cap = lines[i].strip("*").strip()
                p_cap = doc.add_paragraph()
                p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_cap.paragraph_format.space_before = Pt(0)
                p_cap.paragraph_format.space_after = Pt(10)
                add_inline_formatted(p_cap, cap, base_size=9.2, base_color=MUTED, italic_default=True)
                i += 1
            else:
                p_cap = doc.add_paragraph()
                p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_cap.paragraph_format.space_after = Pt(10)
                add_inline_formatted(p_cap, alt_text, base_size=9.2, base_color=MUTED, italic_default=True)
            continue

        # Markdown table
        if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|\s*[-:]+", lines[i + 1]):
            headers = [c.strip() for c in line.strip("|").split("|")]
            i += 2  # skip separator row
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].startswith("|"):
                row_vals = [c.strip() for c in lines[i].strip("|").split("|")]
                rows.append(row_vals)
                i += 1
            add_styled_table(doc, headers, rows)
            continue

        # Bullet list item
        if line.startswith("- "):
            p = doc.add_paragraph(style="List Bullet")
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(3.2)
            add_inline_formatted(p, line[2:].strip(), base_size=10.1)
            i += 1
            continue

        # Numbered list item (explicit per-list numbers so each section restarts cleanly at 1)
        num_match = re.match(r"^(\d+)\.\s+(.*)$", line)
        if num_match:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.32)
            p.paragraph_format.first_line_indent = Inches(-0.22)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(3.2)
            r_num = p.add_run(f"{num_match.group(1)}. ")
            r_num.bold = True
            r_num.font.size = Pt(10.1)
            r_num.font.color.rgb = TEAL_DARK
            add_inline_formatted(p, num_match.group(2).strip(), base_size=10.1)
            i += 1
            continue

        # Normal paragraph
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(1.5)
        p.paragraph_format.space_after = Pt(4.5)
        add_inline_formatted(p, line, base_size=10.3)
        i += 1

    doc.save(str(OUT_DOCX))
    print(f"Generated DOCX: {OUT_DOCX} ({OUT_DOCX.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
