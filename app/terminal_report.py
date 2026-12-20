from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from io import BytesIO

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor

from app.constants import GRADE_SCALE
from app.utils import compute_grade

FONT_NAME = "Times New Roman"
BODY_FONT_SIZE = 12
NAVY = "1F3864"
GOLD = "BF9000"
LIGHT_BLUE = "D9E2F3"
LIGHT_GRAY = "F2F2F2"
ROW_TINT = "F7F9FC"
BORDER_GRAY = "BFBFBF"
WHITE = "FFFFFF"
DARK_GRAY = "404040"


def _round_score(value):
    if value is None or value == "":
        return None
    try:
        return int(
            Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        )
    except (InvalidOperation, TypeError, ValueError):
        return None


def _format_score(value):
    rounded = _round_score(value)
    return str(rounded) if rounded is not None else ""


def _subject_display_total(result):
    return (_round_score(result.class_score) or 0) + (
        _round_score(result.exam_score) or 0
    )


def _format_money(value, currency):
    if value is None or value == "":
        return "—"
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return "—"
    prefix = f"{currency} " if currency else ""
    return f"{prefix}{amount:,.2f}"


def _format_date(value):
    return value.strftime("%d %b %Y") if value else "—"


def _ordinal(value):
    if not value:
        return ""
    number = int(value)
    if 10 <= number % 100 <= 20:
        suffix = "TH"
    else:
        suffix = {1: "ST", 2: "ND", 3: "RD"}.get(number % 10, "TH")
    return f"{number}{suffix}"


def _teacher_remark(average):
    if average >= 80:
        return "Excellent performance. Keep up the outstanding work."
    if average >= 70:
        return "Very good performance. Aim even higher next term."
    if average >= 60:
        return "Good effort. Continue to work hard."
    if average >= 50:
        return "Fair performance. More practice and revision are needed."
    if average >= 40:
        return "Needs improvement. Please seek extra support."
    return "Below expectation. Close parental support is required."


def _style_run(run, size=10, bold=False, italic=False, color=None):
    run.font.name = FONT_NAME
    run.font.size = Pt(max(size, BODY_FONT_SIZE))
    run.bold = bold
    run.italic = italic
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    rpr = run._element.get_or_add_rPr()
    rpr.get_or_add_rFonts().set(qn("w:eastAsia"), FONT_NAME)


def _paragraph(
    container,
    text="",
    size=10,
    bold=False,
    italic=False,
    align=None,
    color=None,
):
    paragraph = container.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    if align is not None:
        paragraph.alignment = align
    if text:
        _style_run(
            paragraph.add_run(text),
            size=size,
            bold=bold,
            italic=italic,
            color=color,
        )
    return paragraph


def _cell_text(cell, text, size=9, bold=False, align=None, color=None):
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    if align is not None:
        paragraph.alignment = align
    _style_run(
        paragraph.add_run(str(text or "")),
        size=size,
        bold=bold,
        color=color,
    )
    return cell


def _shade_cell(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    tc_pr.append(shading)


def _remove_table_borders(table):
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "nil")
        borders.append(element)
    tbl_pr.append(borders)


def _set_table_borders(table, color=BORDER_GRAY, size=4):
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), str(size))
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)
        borders.append(element)
    tbl_pr.append(borders)


def _set_table_cell_margins(table, top=30, start=60, bottom=30, end=60):
    tbl_pr = table._tbl.tblPr
    margins = OxmlElement("w:tblCellMar")
    for side, value in (
        ("top", top),
        ("left", start),
        ("bottom", bottom),
        ("right", end),
    ):
        element = OxmlElement(f"w:{side}")
        element.set(qn("w:w"), str(value))
        element.set(qn("w:type"), "dxa")
        margins.append(element)
    tbl_pr.append(margins)


def _paragraph_bottom_border(paragraph, color=GOLD, size=10, space=1):
    p_pr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), str(space))
    bottom.set(qn("w:color"), color)
    borders.append(bottom)
    p_pr.append(borders)


def _repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def _prevent_row_split(row):
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))


def _set_widths(table, widths):
    table.autofit = False
    for row in table.rows:
        for cell, width in zip(row.cells, widths):
            cell.width = Inches(width)


def _add_page_field(paragraph, instruction):
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    text = OxmlElement("w:instrText")
    text.set(qn("xml:space"), "preserve")
    text.text = instruction
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    value = OxmlElement("w:t")
    value.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(text)
    run._r.append(separate)
    run._r.append(value)
    run._r.append(end)


def _competition_ranks(scored):
    ranked = sorted(scored, key=lambda item: item[1], reverse=True)
    ranks = {}
    last_score = None
    last_rank = 0
    for position, (student_id, score) in enumerate(ranked, start=1):
        if last_score is None or score != last_score:
            last_rank = position
            last_score = score
        ranks[student_id] = last_rank
    return ranks


def _display_data(compiled):
    subjects = compiled["subjects"]
    subject_positions = {}
    for subject in subjects:
        scored = []
        for row in compiled["rows"]:
            result = row["scores"].get(subject.id)
            if result:
                scored.append((row["student"].id, _subject_display_total(result)))
        for student_id, rank in _competition_ranks(scored).items():
            subject_positions[(student_id, subject.id)] = rank

    display = {}
    for row in compiled["rows"]:
        subject_data = {}
        total = 0
        recorded = 0
        for subject in subjects:
            result = row["scores"].get(subject.id)
            if not result:
                subject_data[subject.id] = None
                continue
            rounded_class = _round_score(result.class_score)
            rounded_exam = _round_score(result.exam_score)
            rounded_total = rounded_class + rounded_exam
            grade, remark = compute_grade(rounded_total)
            subject_data[subject.id] = {
                "class_score": rounded_class,
                "exam_score": rounded_exam,
                "total": rounded_total,
                "grade": grade,
                "remark": remark,
                "position": subject_positions.get((row["student"].id, subject.id)),
            }
            total += rounded_total
            recorded += 1
        average = total / recorded if recorded else None
        display[row["student"].id] = {
            "subjects": subject_data,
            "total": total if recorded else None,
            "average": average,
            "average_display": _round_score(average) if recorded else None,
            "recorded": recorded,
            "remark": (
                _teacher_remark(_round_score(average))
                if recorded
                else "No scores recorded for this term."
            ),
            "position": None,
        }

    ranked = [item for item in display.values() if item["recorded"]]
    ranks = _competition_ranks(
        [(student_id, item["average"]) for student_id, item in display.items() if item["recorded"]]
    )
    for student_id, rank in ranks.items():
        display[student_id]["position"] = rank
    for item in display.values():
        item["class_size"] = len(ranked)
    return display


def _grade_bands():
    bands = []
    for index, (lower, letter, label) in enumerate(GRADE_SCALE):
        upper = 100 if index == 0 else int(GRADE_SCALE[index - 1][0]) - 1
        bands.append((f"{int(lower)}% - {upper}%", letter, label.upper()))
    return bands


def _add_header(document, school, logo_path, page_break_before=False):
    first_paragraph = None
    if logo_path:
        paragraph = _paragraph(document, align=WD_ALIGN_PARAGRAPH.CENTER)
        paragraph.paragraph_format.space_after = Pt(1)
        paragraph.add_run().add_picture(str(logo_path), width=Inches(0.62))
        first_paragraph = paragraph

    school_name = (school.get("name") or "School Name").upper()
    name_paragraph = _paragraph(
        document,
        school_name,
        size=18,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        color=NAVY,
    )
    if first_paragraph is None:
        first_paragraph = name_paragraph
    if page_break_before:
        first_paragraph.paragraph_format.page_break_before = True

    address = (school.get("address") or "").strip()
    if address:
        _paragraph(
            document,
            address.upper(),
            size=8.5,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            color=DARK_GRAY,
        )

    contact = []
    if school.get("phone"):
        contact.append(f"Tel: {school['phone']}")
    if school.get("email"):
        contact.append(f"Email: {school['email']}")
    if contact:
        _paragraph(
            document,
            "  |  ".join(contact),
            size=8.5,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            color=DARK_GRAY,
        )

    motto = (school.get("motto") or "").strip()
    if motto:
        _paragraph(
            document,
            motto,
            size=8,
            italic=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            color=DARK_GRAY,
        )

    title = _paragraph(
        document,
        "TERMINAL REPORT",
        size=17,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        color=NAVY,
    )
    title.paragraph_format.space_before = Pt(3)
    title.paragraph_format.space_after = Pt(3)
    _paragraph_bottom_border(title, color=GOLD, size=12, space=2)


def _section_title(document, text, space_before=6):
    paragraph = _paragraph(
        document,
        text.upper(),
        size=9,
        bold=True,
        color=NAVY,
    )
    paragraph.paragraph_format.space_before = Pt(space_before)
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.keep_with_next = True
    _paragraph_bottom_border(paragraph, color=BORDER_GRAY, size=4, space=1)
    return paragraph


def _add_student_details(document, compiled, row, display, term, next_term):
    student = row["student"]
    position_text = ""
    if display["position"]:
        position_text = (
            f"{_ordinal(display['position'])} OF {display['class_size']}"
        )

    details = [
        (
            "Student Name:",
            student.full_name.upper(),
            "Total Score:",
            f"{_format_score(display['total']) or '—'} OUT OF "
            f"{_format_score(compiled['total_possible'])}",
        ),
        (
            "Student's ID:",
            student.admission_no,
            "Average Score:",
            _format_score(display["average_display"]) or "—",
        ),
        (
            "Class:",
            student.school_class.name,
            "Position in Class:",
            position_text,
        ),
        (
            "Academic Year:",
            term.academic_year,
            "Term:",
            term.name,
        ),
        (
            "No. On Roll:",
            str(len(compiled["students"])),
            "Vacation Date:",
            _format_date(term.end_date),
        ),
        (
            "Reopening Date:",
            _format_date(next_term.start_date if next_term else None),
            "Issued:",
            _format_date(date.today()),
        ),
    ]

    table = document.add_table(rows=0, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _remove_table_borders(table)
    _set_table_cell_margins(table, top=10, start=50, bottom=10, end=50)
    for label_a, value_a, label_b, value_b in details:
        cells = table.add_row().cells
        _shade_cell(cells[0], LIGHT_GRAY)
        _shade_cell(cells[2], LIGHT_GRAY)
        _cell_text(
            cells[0],
            label_a,
            size=8.5,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.RIGHT,
            color=NAVY,
        )
        _cell_text(cells[1], value_a, size=9, bold=True)
        _cell_text(
            cells[2],
            label_b,
            size=8.5,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.RIGHT,
            color=NAVY,
        )
        _cell_text(cells[3], value_b, size=9, bold=True)
    _set_widths(table, (1.35, 2.15, 1.45, 2.32))


def _add_subject_table(document, compiled, display):
    _section_title(document, "Academic Performance", space_before=4)
    headers = (
        "SUBJECTS",
        "CLASS\n(30%)",
        "EXAM\n(70%)",
        "TOTAL\n(100%)",
        "POSITION",
        "GRADE",
        "REMARKS",
    )
    table = document.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(table, color=BORDER_GRAY, size=4)
    _set_table_cell_margins(table, top=10, start=50, bottom=10, end=50)
    header_row = table.rows[0]
    _repeat_header(header_row)
    _prevent_row_split(header_row)
    for cell, heading in zip(header_row.cells, headers):
        _shade_cell(cell, NAVY)
        _cell_text(
            cell,
            heading,
            size=7.5,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            color=WHITE,
        )

    for index, subject in enumerate(compiled["subjects"]):
        score = display["subjects"].get(subject.id)
        cells = table.add_row().cells
        _prevent_row_split(table.rows[-1])
        if index % 2:
            for cell in cells:
                _shade_cell(cell, ROW_TINT)
        _cell_text(cells[0], subject.name, size=8.5)
        _cell_text(
            cells[1],
            score["class_score"] if score else "",
            size=8.5,
            align=WD_ALIGN_PARAGRAPH.CENTER,
        )
        _cell_text(
            cells[2],
            score["exam_score"] if score else "",
            size=8.5,
            align=WD_ALIGN_PARAGRAPH.CENTER,
        )
        _cell_text(
            cells[3],
            score["total"] if score else "",
            size=8.5,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
        )
        _cell_text(
            cells[4],
            _ordinal(score["position"]) if score else "",
            size=8.5,
            align=WD_ALIGN_PARAGRAPH.CENTER,
        )
        _cell_text(
            cells[5],
            score["grade"] if score else "",
            size=8.5,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            color=NAVY,
        )
        _cell_text(cells[6], score["remark"] if score else "", size=8.5)

    _set_widths(table, (2.05, 0.75, 0.75, 0.75, 0.75, 0.6, 1.62))


def _add_behaviour(document, row):
    _section_title(document, "Attendance & Conduct", space_before=4)
    counts = row["attendance"]
    attendance = (
        f"Present: {counts.get('Present', 0)}    "
        f"Absent: {counts.get('Absent', 0)}    "
        f"Late: {counts.get('Late', 0)}    "
        f"Excused: {counts.get('Excused', 0)}    "
        f"Total: {row['attendance_total']} day(s)    "
        f"Attendance Rate: {row['attendance_rate']}%"
    )
    paragraph = _paragraph(document, "", size=8.5)
    _style_run(paragraph.add_run("ATTENDANCE: "), size=8.5, bold=True, color=NAVY)
    _style_run(paragraph.add_run(attendance), size=8.5)

    table = document.add_table(rows=2, cols=3)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(table, color=BORDER_GRAY, size=4)
    _set_table_cell_margins(table, top=10, start=60, bottom=10, end=60)
    for cell, label in zip(table.rows[0].cells, ("CONDUCT", "ATTITUDE", "INTEREST")):
        _shade_cell(cell, LIGHT_BLUE)
        _cell_text(
            cell,
            label,
            size=8,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            color=NAVY,
        )
    table.rows[1].height = Inches(0.2)
    for cell in table.rows[1].cells:
        _cell_text(cell, "", size=8.5)
    _set_widths(table, (2.42, 2.42, 2.43))


def _add_fees(document, row, term, currency):
    fees = row["fees"]
    _section_title(
        document,
        f"School Fees — {term.name}, {term.academic_year}",
        space_before=4,
    )
    headers = (
        "FEES BILLED",
        "AMOUNT PAID",
        "BALANCE DUE",
        "STATUS",
        "DUE DATE",
    )
    values = (
        _format_money(fees["billed"], currency),
        _format_money(fees["paid"], currency),
        _format_money(fees["balance"], currency),
        fees["status"],
        _format_date(fees["due_date"]),
    )
    fills = {
        "Paid": "E2EFDA",
        "Part payment": "FFF2CC",
        "Unpaid": "FCE4D6",
        "Not invoiced": "DDEBF7",
        "No fee record": "EDEDED",
    }

    table = document.add_table(rows=2, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(table, color=BORDER_GRAY, size=4)
    _set_table_cell_margins(table, top=10, start=50, bottom=10, end=50)
    for cell, heading in zip(table.rows[0].cells, headers):
        _shade_cell(cell, NAVY)
        _cell_text(
            cell,
            heading,
            size=7.5,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            color=WHITE,
        )
    for index, (cell, value) in enumerate(zip(table.rows[1].cells, values)):
        if index == 3:
            _shade_cell(cell, fills.get(value, LIGHT_GRAY))
        _cell_text(
            cell,
            value,
            size=8.5,
            bold=index != 3,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            color=NAVY if index == 2 else None,
        )
    _set_widths(table, (1.5, 1.4, 1.4, 1.45, 1.52))

    if not fees["invoiced"]:
        note = (
            "No fee record has been set up for this class and term."
            if fees["billed"] is None
            else "Fee schedule amount is shown; an invoice has not yet been generated."
        )
        note_paragraph = _paragraph(
            document, note, size=7.5, italic=True, color=DARK_GRAY
        )
        note_paragraph.paragraph_format.space_before = Pt(2)


def _add_remarks(document, display):
    _section_title(document, "Class Teacher's Remarks", space_before=4)
    table = document.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(table, color=BORDER_GRAY, size=4)
    _set_table_cell_margins(table, top=40, start=80, bottom=40, end=80)
    cell = table.rows[0].cells[0]
    _shade_cell(cell, ROW_TINT)
    _cell_text(cell, display["remark"], size=8.5)
    _set_widths(table, (7.27,))


def _add_signatures(document):
    table = document.add_table(rows=2, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _remove_table_borders(table)
    _set_table_cell_margins(table, top=0, start=0, bottom=0, end=0)
    table.rows[0].height = Inches(0.2)
    for cell in table.rows[0].cells:
        paragraph = cell.paragraphs[0]
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)
        _style_run(paragraph.add_run(" "), size=8.5)
        _paragraph_bottom_border(paragraph, color="000000", size=6, space=1)
    _cell_text(
        table.rows[1].cells[0],
        "Class Teacher's Signature",
        size=8,
        color=DARK_GRAY,
    )
    _cell_text(
        table.rows[1].cells[1],
        "Principal's Signature / Stamp",
        size=8,
        align=WD_ALIGN_PARAGRAPH.RIGHT,
        color=DARK_GRAY,
    )
    _set_widths(table, (3.63, 3.64))


def _add_grade_interpretation(document):
    _section_title(document, "Grade Interpretation", space_before=4)
    paragraph = _paragraph(document, "", size=12)
    for index, (lower, letter, label) in enumerate(_grade_bands()):
        if index:
            _style_run(paragraph.add_run("  •  "), size=12, color=DARK_GRAY)
        _style_run(paragraph.add_run(f"{letter} "), size=12, bold=True, color=NAVY)
        _style_run(paragraph.add_run(f"({lower}) {label}"), size=12)


def _add_prepared_by(document, school):
    name = school.get("name") or "the school"
    contact = school.get("phone") or school.get("email") or ""
    text = f"This report card was prepared by: {name}"
    if contact:
        text += f"  ({contact})"
    paragraph = _paragraph(
        document,
        text,
        size=7.5,
        italic=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        color=DARK_GRAY,
    )
    paragraph.paragraph_format.space_before = Pt(3)


def _add_footer(section, school):
    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    school_name = school.get("name") or "School"
    _style_run(
        paragraph.add_run(f"{school_name}  |  Terminal Report  |  Page "),
        size=7.5,
        color=DARK_GRAY,
    )
    _add_page_field(paragraph, "PAGE")
    _style_run(paragraph.add_run(" of "), size=7.5, color=DARK_GRAY)
    _add_page_field(paragraph, "NUMPAGES")


def _add_student_report(
    document,
    compiled,
    row,
    display,
    school,
    term,
    next_term,
    logo_path,
    page_break_before=False,
):
    _add_header(
        document, school, logo_path, page_break_before=page_break_before
    )
    _add_student_details(document, compiled, row, display, term, next_term)
    _add_subject_table(document, compiled, display)
    _add_behaviour(document, row)
    _add_fees(document, row, term, school.get("currency") or "")
    _add_remarks(document, display)
    _add_signatures(document)
    _add_grade_interpretation(document)
    _add_prepared_by(document, school)


def build_terminal_report_docx(
    compiled,
    term,
    school,
    rows=None,
    next_term=None,
    logo_path=None,
):
    report_rows = list(rows if rows is not None else compiled["rows"])
    display = _display_data(compiled)
    document = Document()
    document.core_properties.title = "Terminal Report"
    document.core_properties.author = school.get("name") or "School"

    normal = document.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = Pt(BODY_FONT_SIZE)
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(
        qn("w:eastAsia"), FONT_NAME
    )

    section = document.sections[0]
    section.orientation = WD_ORIENT.PORTRAIT
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = Mm(10)
    section.bottom_margin = Mm(10)
    section.left_margin = Mm(12.7)
    section.right_margin = Mm(12.7)
    section.header_distance = Mm(6)
    section.footer_distance = Mm(6)
    _add_footer(section, school)

    for index, row in enumerate(report_rows):
        _add_student_report(
            document,
            compiled,
            row,
            display[row["student"].id],
            school,
            term,
            next_term,
            logo_path,
            page_break_before=index > 0,
        )

    buffer = BytesIO()
    document.save(buffer)
    buffer.seek(0)
    return buffer
