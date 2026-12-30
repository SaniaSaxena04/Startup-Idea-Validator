from io import BytesIO
from typing import Literal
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

PALETTES = {
    "color": {
        "banner_bg": colors.HexColor("#0F172A"),
        "banner_accent": colors.HexColor("#2563EB"),
        "banner_text": colors.white,
        "banner_sub": colors.HexColor("#CBD5E1"),
        "heading": colors.HexColor("#1E3A8A"),
        "body": colors.HexColor("#1E293B"),
        "muted": colors.HexColor("#64748B"),
        "rule": colors.HexColor("#1E3A8A"),
        "border": colors.HexColor("#CBD5E1"),
        "table_header_bg": colors.HexColor("#1E3A8A"),
        "table_header_fg": colors.white,
        "zebra_even": colors.HexColor("#F8FAFC"),
        "zebra_odd": colors.white,
        "spotlight_bg": colors.HexColor("#EFF6FF"),
        "spotlight_border": colors.HexColor("#93C5FD"),
        "badge_avail": colors.HexColor("#047857"),
        "badge_unavail": colors.HexColor("#64748B"),
        "caveat_bg": colors.HexColor("#FFFBEB"),
        "caveat_border": colors.HexColor("#F59E0B"),
    },
    "bw": {
        "banner_bg": colors.white,
        "banner_accent": colors.black,
        "banner_text": colors.black,
        "banner_sub": colors.HexColor("#333333"),
        "heading": colors.black,
        "body": colors.black,
        "muted": colors.HexColor("#333333"),
        "rule": colors.black,
        "border": colors.black,
        "table_header_bg": colors.HexColor("#E5E7EB"),
        "table_header_fg": colors.black,
        "zebra_even": colors.HexColor("#F5F5F5"),
        "zebra_odd": colors.white,
        "spotlight_bg": colors.HexColor("#F9FAFB"),
        "spotlight_border": colors.black,
        "badge_avail": colors.black,
        "badge_unavail": colors.HexColor("#4B5563"),
        "caveat_bg": colors.white,
        "caveat_border": colors.black,
    },
}


def _make_page_chrome(palette: dict, mode: str):
    mode_label = "B&W Edition" if mode == "bw" else "Color Edition"

    def _draw(canvas, doc):
        canvas.saveState()
        page_num = canvas.getPageNumber()
        width, height = A4
        margin = 0.75 * inch

        # Top running rule on pages 2+
        if page_num > 1:
            canvas.setFont("Helvetica", 8)
            canvas.setFillColor(palette["muted"])
            canvas.drawString(margin, height - 0.5 * inch, "Startup Validation Report")
            canvas.drawRightString(width - margin, height - 0.5 * inch, mode_label)
            canvas.setStrokeColor(palette["border"])
            canvas.setLineWidth(0.5)
            canvas.line(margin, height - 0.56 * inch, width - margin, height - 0.56 * inch)

        # Bottom footer
        canvas.setStrokeColor(palette["border"])
        canvas.setLineWidth(0.5)
        canvas.line(margin, 0.62 * inch, width - margin, 0.62 * inch)

        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(palette["muted"])
        canvas.drawString(
            margin,
            0.42 * inch,
            f"Team Draco — Startup Idea Validator ({mode_label})",
        )
        canvas.drawRightString(width - margin, 0.42 * inch, f"Page {page_num}")
        canvas.restoreState()

    return _draw


def build_report_pdf(
    report: StartupReportResponse,
    mode: Literal["color", "bw"] = "color",
) -> bytes:
    """Render a StartupReportResponse into styled multi-page PDF bytes (Color or B&W)."""
    resolved_mode: Literal["color", "bw"] = "bw" if mode == "bw" else "color"
    pal = PALETTES[resolved_mode]

    buffer = BytesIO()
    usable_width = A4[0] - 1.5 * inch

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.82 * inch,
        title=f"{report.startup_name} - Validation Report",
        author="Team Draco - Startup Idea Validator",
    )

    styles = getSampleStyleSheet()

    banner_kicker = ParagraphStyle(
        "BannerKicker",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        fontName="Helvetica-Bold",
        textColor=pal["banner_accent"] if resolved_mode == "bw" else colors.HexColor("#93C5FD"),
        spaceAfter=4,
    )
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=20,
        leading=25,
        fontName="Helvetica-Bold",
        textColor=pal["banner_text"],
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontSize=9.2,
        leading=13,
        textColor=pal["banner_sub"],
    )
    h2_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=12,
        leading=15.5,
        fontName="Helvetica-Bold",
        textColor=pal["heading"],
        spaceBefore=2,
        spaceAfter=4,
    )
    status_style = ParagraphStyle(
        "SectionStatus",
        parent=styles["Normal"],
        fontSize=7.5,
        leading=10,
        fontName="Helvetica-Bold",
        alignment=2,  # RIGHT
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=pal["body"],
        spaceAfter=5,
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
        textColor=pal["body"],
    )
    table_header = ParagraphStyle(
        "TableHeader",
        parent=table_text,
        fontName="Helvetica-Bold",
        textColor=pal["table_header_fg"],
    )

    story = []

    # Cover / Editorial Header Banner
    edition_text = "BLACK & WHITE EDITION" if resolved_mode == "bw" else "EXECUTIVE COLOR EDITION"
    available_count = sum(
        1 for s in report.sections if getattr(s, "status", "available") != "unavailable"
    )
    meta_line = (
        f"Generated: {escape(report.generated_at)} &nbsp;|&nbsp; "
        f"Sections: {available_count}/{len(report.sections)} Available &nbsp;|&nbsp; "
        f"Missing Agents: {len(report.missing_agents or [])}"
    )

    banner_tbl = Table(
        [
            [Paragraph(edition_text, banner_kicker)],
            [Paragraph(escape(report.startup_name), title_style)],
            [Paragraph(meta_line, subtitle_style)],
        ],
        colWidths=[usable_width],
    )
    banner_style_cmds = [
        ("BACKGROUND", (0, 0), (-1, -1), pal["banner_bg"]),
        ("LEFTPADDING", (0, 0), (-1, -1), 16),
        ("RIGHTPADDING", (0, 0), (-1, -1), 16),
        ("TOPPADDING", (0, 0), (0, 0), 14),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 14),
        ("TOPPADDING", (0, 1), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -2), 2),
        ("LINEBEFORE", (0, 0), (0, -1), 4, pal["banner_accent"]),
    ]
    if resolved_mode == "bw":
        banner_style_cmds.append(("BOX", (0, 0), (-1, -1), 1.2, colors.black))
    banner_tbl.setStyle(TableStyle(banner_style_cmds))
    story.append(banner_tbl)
    story.append(Spacer(1, 14))

    # Sections
    for sec in report.sections:
        sec_status = (getattr(sec, "status", "available") or "available").lower()
        is_avail = sec_status != "unavailable"
        is_spotlight = sec.number in (1, 12)

        badge_color = pal["badge_avail"] if is_avail else pal["badge_unavail"]
        badge_text = f"[{sec_status.upper()}]"

        header_tbl = Table(
            [
                [
                    Paragraph(f"{sec.number}. {escape(sec.title)}", h2_style),
                    Paragraph(
                        f'<font color="#{badge_color.hexval()[2:]}">{escape(badge_text)}</font>',
                        status_style,
                    ),
                ]
            ],
            colWidths=[usable_width * 0.78, usable_width * 0.22],
        )
        header_tbl.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.75, pal["border"]),
                ]
            )
        )

        sec_flowables = [header_tbl, Spacer(1, 5)]

        for para in (sec.content or "").split("\n\n"):
            if para.strip():
                sec_flowables.append(
                    Paragraph(escape(para.strip()).replace("\n", "<br/>"), body_style)
                )

        for b in sec.bullets:
            sec_flowables.append(Paragraph(f"&bull;&nbsp;{escape(str(b))}", bullet_style))

        if sec.table_headers and sec.table_rows:
            data = [[Paragraph(escape(h), table_header) for h in sec.table_headers]]
            for row in sec.table_rows:
                data.append([Paragraph(escape(str(cell)), table_text) for cell in row])

            col_widths = [usable_width / len(sec.table_headers)] * len(sec.table_headers)
            if len(sec.table_headers) == 2:
                col_widths = [usable_width * 0.26, usable_width * 0.74]

            tbl = Table(data, colWidths=col_widths, repeatRows=1)
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), pal["table_header_bg"]),
                        (
                            "ROWBACKGROUNDS",
                            (0, 1),
                            (-1, -1),
                            [pal["zebra_odd"], pal["zebra_even"]],
                        ),
                        ("GRID", (0, 0), (-1, -1), 0.6, pal["border"]),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            sec_flowables.append(Spacer(1, 4))
            sec_flowables.append(tbl)

        if is_spotlight:
            card = Table([[sec_flowables]], colWidths=[usable_width])
            card.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), pal["spotlight_bg"]),
                        ("BOX", (0, 0), (-1, -1), 1.0, pal["spotlight_border"]),
                        ("LEFTPADDING", (0, 0), (-1, -1), 12),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                        ("TOPPADDING", (0, 0), (-1, -1), 10),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                    ]
                )
            )
            story.append(card)
        else:
            story.extend(sec_flowables)

        story.append(Spacer(1, 10))

    # Limitations
    if report.limitations:
        story.append(HRFlowable(width="100%", thickness=0.9, color=pal["caveat_border"]))
        story.append(Spacer(1, 4))
        story.append(Paragraph("Limitations & Data Availability Notes", h2_style))
        for item in report.limitations:
            story.append(Paragraph(f"&bull;&nbsp;{escape(item)}", bullet_style))

    on_page = _make_page_chrome(pal, resolved_mode)
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes