from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.schemas.report_schema import StartupReportResponse


def _add_page_number(canvas, doc):
    canvas.saveState()
    page_num = canvas.getPageNumber()
    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawString(0.75 * inch, 0.45 * inch, "Team Draco — Startup Idea Validator")
    canvas.drawRightString(A4[0] - 0.75 * inch, 0.45 * inch, f"Page {page_num}")
    canvas.restoreState()


def build_report_pdf(report: StartupReportResponse) -> bytes:
    """Render a StartupReportResponse into valid multi-page PDF bytes."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=f"{report.startup_name} - Validation Report",
        author="Team Draco - Startup Idea Validator",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=22,
        leading=26,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#475569"),
        spaceAfter=14,
    )
    h2_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#1E3A8A"),
        spaceBefore=14,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontSize=9.8,
        leading=14,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=6,
    )
    bullet_style = ParagraphStyle(
        "Bullet",
        parent=body_style,
        leftIndent=14,
        bulletIndent=4,
        spaceAfter=3,
    )
    table_text = ParagraphStyle(
        "TableText",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#1E293B"),
    )
    table_header = ParagraphStyle(
        "TableHeader",
        parent=table_text,
        fontName="Helvetica-Bold",
        textColor=colors.white,
    )

    story = []

    # Cover / Header Block
    story.append(Paragraph("Startup Validation Report", subtitle_style))
    story.append(Paragraph(escape(report.startup_name), title_style))
    story.append(
        Paragraph(
            f"Generated on: {escape(report.generated_at)} &nbsp;|&nbsp; Project: Team Draco",
            subtitle_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#1E3A8A")))
    story.append(Spacer(1, 10))

    # Sections
    for sec in report.sections:
        story.append(Paragraph(f"{sec.number}. {escape(sec.title)}", h2_style))
        for para in (sec.content or "").split("\n\n"):
            if para.strip():
                story.append(Paragraph(escape(para.strip()).replace("\n", "<br/>"), body_style))

        for b in sec.bullets:
            story.append(Paragraph(f"&bull;&nbsp;{escape(str(b))}", bullet_style))

        if sec.table_headers and sec.table_rows:
            data = [[Paragraph(escape(h), table_header) for h in sec.table_headers]]
            for row in sec.table_rows:
                data.append([Paragraph(escape(str(cell)), table_text) for cell in row])

            usable_width = A4[0] - 1.5 * inch
            col_widths = [usable_width / len(sec.table_headers)] * len(sec.table_headers)
            if len(sec.table_headers) == 2:
                col_widths = [usable_width * 0.24, usable_width * 0.76]

            tbl = Table(data, colWidths=col_widths, repeatRows=1)
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            story.append(Spacer(1, 6))
            story.append(tbl)

        story.append(Spacer(1, 6))

    # Limitations
    if report.limitations:
        story.append(HRFlowable(width="100%", thickness=0.75, color=colors.HexColor("#CBD5E1")))
        story.append(Paragraph("Limitations & Data Availability Notes", h2_style))
        for item in report.limitations:
            story.append(Paragraph(f"&bull;&nbsp;{escape(item)}", bullet_style))

    doc.build(story, onFirstPage=_add_page_number, onLaterPages=_add_page_number)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes