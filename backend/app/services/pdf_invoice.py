from datetime import datetime, timezone
from decimal import Decimal
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models import Branch, CateringInvoice
from app.utils.storage import save_invoice_pdf_bytes

BRAND_DARK = colors.HexColor("#17120F")
BRAND_ACCENT = colors.HexColor("#E0531F")
BRAND_GOLD = colors.HexColor("#E4A12E")
BRAND_CREAM = colors.HexColor("#FAF6F1")
BRAND_MUTED = colors.HexColor("#6C5E56")
BRAND_BORDER = colors.HexColor("#E5DBD1")
BRAND_SUCCESS = colors.HexColor("#18864B")


def _fmt_ngn(value: Decimal | float | int) -> str:
    # Helvetica does not include the Unicode Naira glyph; NGN renders cleanly in every PDF viewer
    return f"NGN {Decimal(value):,.2f}"


def render_catering_invoice_pdf_bytes(invoice: CateringInvoice, branch: Branch) -> bytes:
    """Render a branded Meenah Shawarma catering PDF invoice in memory and return raw PDF bytes."""
    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Meenah Shawarma Invoice {invoice.invoice_number}",
        author="Meenah Shawarma",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "BrandTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=colors.white,
        leading=22,
    )
    sub_light = ParagraphStyle(
        "SubLight",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#DFD5CC"),
        leading=13,
    )
    inv_num_style = ParagraphStyle(
        "InvNum",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        textColor=BRAND_GOLD,
        alignment=2,
        leading=17,
    )
    right_light = ParagraphStyle(
        "RightLight",
        parent=sub_light,
        alignment=2,
    )
    label_style = ParagraphStyle(
        "Label",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        textColor=BRAND_ACCENT,
        leading=12,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        textColor=BRAND_DARK,
        leading=14,
    )
    bold_body = ParagraphStyle(
        "BoldBody",
        parent=body_style,
        fontName="Helvetica-Bold",
    )

    story = []

    # 1. Brand Dark Header Banner
    issue_date = (
        invoice.created_at.strftime("%d %b %Y")
        if invoice.created_at
        else datetime.now(timezone.utc).strftime("%d %b %Y")
    )
    header_table = Table(
        [
            [
                Paragraph("MEENAH SHAWARMA", title_style),
                Paragraph(f"INVOICE #{invoice.invoice_number}", inv_num_style),
            ],
            [
                Paragraph(f"{branch.name}<br/>{branch.address}<br/>Tel: {branch.phone}", sub_light),
                Paragraph(
                    f"Issued: {issue_date}<br/>Event Date: {invoice.event_date.strftime('%d %b %Y')}<br/>Status: {invoice.status.value.replace('_', ' ').upper()}",
                    right_light,
                ),
            ],
        ],
        colWidths=[102 * mm, 72 * mm],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), BRAND_DARK),
                ("TOPPADDING", (0, 0), (-1, 0), 14),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 14),
                ("LEFTPADDING", (0, 0), (0, -1), 14),
                ("RIGHTPADDING", (1, 0), (1, -1), 14),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(header_table)
    story.append(Spacer(1, 10 * mm))

    # 2. Client & Event Details Box
    client_table = Table(
        [
            [Paragraph("BILLED TO", label_style), Paragraph("EVENT VENUE & SCHEDULE", label_style)],
            [
                Paragraph(
                    f"<b>{invoice.client_name}</b><br/>Phone / WhatsApp: {invoice.client_phone}",
                    body_style,
                ),
                Paragraph(
                    f"<b>{invoice.event_location}</b><br/>Event Date: {invoice.event_date.strftime('%A, %d %B %Y')}",
                    body_style,
                ),
            ],
        ],
        colWidths=[87 * mm, 87 * mm],
    )
    client_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), BRAND_CREAM),
                ("BOX", (0, 0), (-1, -1), 0.75, BRAND_BORDER),
                ("TOPPADDING", (0, 0), (-1, 0), 9),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 10),
                ("LEFTPADDING", (0, 0), (-1, -1), 11),
                ("RIGHTPADDING", (0, 0), (-1, -1), 11),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(client_table)
    story.append(Spacer(1, 8 * mm))

    # 3. Itemized Catering Line Items Table
    rows = [["ITEM DESCRIPTION", "QTY", "UNIT PRICE", "LINE TOTAL"]]
    for item in invoice.line_items_json:
        qty = int(item.get("quantity", 0))
        unit_price = Decimal(str(item.get("unit_price", "0")))
        line_total = Decimal(str(item.get("line_total", unit_price * qty)))
        rows.append(
            [
                Paragraph(str(item.get("description", "")), body_style),
                str(qty),
                _fmt_ngn(unit_price),
                _fmt_ngn(line_total),
            ]
        )

    items_table = Table(rows, colWidths=[88 * mm, 18 * mm, 34 * mm, 34 * mm])
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), BRAND_DARK),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 9.2),
                ("ALIGN", (1, 0), (1, -1), "CENTER"),
                ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BRAND_CREAM]),
                ("LINEBELOW", (0, 0), (-1, -1), 0.5, BRAND_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(items_table)
    story.append(Spacer(1, 7 * mm))

    # 4. Financial Totals & Deposit / Balance Breakdown
    balance_due = max(Decimal("0.00"), Decimal(invoice.total_amount) - Decimal(invoice.amount_paid))
    totals_rows = [
        ["", "Subtotal", _fmt_ngn(invoice.subtotal)],
    ]
    if Decimal(invoice.discount) > Decimal("0"):
        totals_rows.append(["", "Event Discount", f"-{_fmt_ngn(invoice.discount)}"])
    totals_rows.extend(
        [
            ["", Paragraph("<b>Total Amount</b>", bold_body), Paragraph(f"<b>{_fmt_ngn(invoice.total_amount)}</b>", bold_body)],
            ["", "Deposit Required", _fmt_ngn(invoice.deposit_required)],
            ["", "Amount Paid", _fmt_ngn(invoice.amount_paid)],
            [
                "",
                Paragraph("<b>BALANCE DUE</b>", ParagraphStyle("BalL", parent=bold_body, textColor=BRAND_ACCENT, fontSize=10.5)),
                Paragraph(f"<b>{_fmt_ngn(balance_due)}</b>", ParagraphStyle("BalR", parent=bold_body, textColor=BRAND_ACCENT, fontSize=10.5, alignment=2)),
            ],
        ]
    )

    totals_table = Table(totals_rows, colWidths=[88 * mm, 48 * mm, 38 * mm])
    totals_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (1, 0), (1, -1), "LEFT"),
                ("ALIGN", (2, 0), (2, -1), "RIGHT"),
                ("FONTSIZE", (1, 0), (2, -1), 9.5),
                ("LINEABOVE", (1, -1), (2, -1), 1.0, BRAND_ACCENT),
                ("TOPPADDING", (1, 0), (2, -1), 5),
                ("BOTTOMPADDING", (1, 0), (2, -1), 5),
                ("TEXTCOLOR", (2, -2), (2, -2), BRAND_SUCCESS),
            ]
        )
    )
    story.append(totals_table)
    story.append(Spacer(1, 10 * mm))

    # 5. Official Branch Bank Details & Payment Terms
    bank_table = Table(
        [
            [
                Paragraph(
                    f"<font color='#E4A12E'><b>OFFICIAL BANK TRANSFER DETAILS ({branch.state.upper()} BRANCH)</b></font><br/>"
                    f"Bank: <b>{branch.bank_name}</b> &nbsp;|&nbsp; Account Number: <b>{branch.account_number}</b><br/>"
                    f"Account Name: <b>{branch.account_name}</b><br/><br/>"
                    f"<font color='#CFC4BA' size='8'>Payment Terms: Deposit confirms your event booking date. "
                    f"Remaining balance is due at least 24 hours before event dispatch. Please quote <b>{invoice.invoice_number}</b> on transfer.</font>",
                    ParagraphStyle("BankLight", parent=sub_light, textColor=colors.white, fontSize=9.2, leading=14),
                )
            ]
        ],
        colWidths=[174 * mm],
    )
    bank_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), BRAND_DARK),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ]
        )
    )
    story.append(bank_table)

    doc.build(story)
    return buffer.getvalue()


def generate_catering_invoice_pdf(invoice: CateringInvoice, branch: Branch) -> str:
    """Render and persist a branded PDF to configured storage (local or S3/R2)."""
    pdf_bytes = render_catering_invoice_pdf_bytes(invoice, branch)
    return save_invoice_pdf_bytes(invoice.invoice_number, pdf_bytes)
