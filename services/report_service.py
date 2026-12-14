import io
from datetime import datetime
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _pdf_currency(symbol: str) -> str:
    """Use an ASCII-safe currency label for built-in ReportLab Helvetica fonts."""
    if symbol == "₹":
        return "INR "
    if symbol == "€":
        return "EUR "
    if symbol == "£":
        return "GBP "
    return f"{symbol}"


def subscriptions_to_dataframe(subscriptions) -> pd.DataFrame:
    """Convert Subscription ORM list into a clean Pandas DataFrame."""
    rows = []
    for s in subscriptions:
        rows.append(
            {
                "ID": s.id,
                "Service Name": s.service_name,
                "Category": s.category.name if s.category else "Other",
                "Amount": round(float(s.amount), 2),
                "Billing Frequency": s.billing_frequency,
                "Monthly Equivalent": s.monthly_cost,
                "Yearly Equivalent": s.yearly_cost,
                "Start Date": s.start_date.strftime("%Y-%m-%d") if s.start_date else "",
                "Next Payment Date": (
                    s.next_payment_date.strftime("%Y-%m-%d") if s.next_payment_date else ""
                ),
                "Payment Method": s.payment_method,
                "Status": s.status,
                "Usage": s.usage_frequency,
            }
        )
    return pd.DataFrame(rows)


def payments_to_dataframe(payments) -> pd.DataFrame:
    """Convert PaymentHistory ORM list into a clean Pandas DataFrame."""
    rows = []
    for p in payments:
        rows.append(
            {
                "Payment ID": p.id,
                "Service Name": p.subscription.service_name if p.subscription else "N/A",
                "Category": (
                    p.subscription.category.name
                    if p.subscription and p.subscription.category
                    else "Other"
                ),
                "Amount": round(float(p.amount), 2),
                "Payment Date": p.payment_date.strftime("%Y-%m-%d") if p.payment_date else "",
                "Due Date": p.due_date.strftime("%Y-%m-%d") if p.due_date else "",
                "Payment Method": p.payment_method,
                "Status": p.payment_status,
                "Transaction Ref": p.transaction_ref or "",
            }
        )
    return pd.DataFrame(rows)


def export_dataframe_csv(df: pd.DataFrame) -> bytes:
    """Serialize DataFrame to UTF-8 CSV bytes."""
    buffer = io.StringIO()
    df.to_csv(buffer, index=False)
    return buffer.getvalue().encode("utf-8-sig")


def generate_expense_pdf(
    user,
    subscriptions,
    payments,
    metrics: dict,
    report_title: str = "Subscription & Recurring Expense Report",
    period_label: str = "All Active & Historical Records",
) -> bytes:
    """Generate a formatted multi-section PDF expense report using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.6 * cm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#64748b"),
        spaceAfter=14,
    )
    section_style = ParagraphStyle(
        "SectionHeader",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#4f46e5"),
        spaceBefore=12,
        spaceAfter=8,
    )

    curr = _pdf_currency(user.currency_symbol)
    elements = [
        Paragraph(f"SubPulse — {report_title}", title_style),
        Paragraph(
            f"Account: {user.full_name} ({user.email}) | Period: {period_label} | Generated: {datetime.now().strftime('%d %b %Y, %H:%M')}",
            subtitle_style,
        ),
    ]

    # Summary KPI table
    most_exp = (
        f"{metrics['most_expensive'].service_name} ({curr}{metrics['most_expensive'].monthly_cost:,.2f}/mo)"
        if metrics.get("most_expensive")
        else "N/A"
    )
    summary_data = [
        ["Metric", "Value", "Metric", "Value"],
        [
            "Active Subscriptions",
            str(metrics.get("active_count", 0)),
            "Monthly Commitment",
            f"{curr}{metrics.get('total_monthly', 0):,.2f}",
        ],
        [
            "Average Monthly / Sub",
            f"{curr}{metrics.get('avg_monthly', 0):,.2f}",
            "Yearly Commitment",
            f"{curr}{metrics.get('total_yearly', 0):,.2f}",
        ],
        [
            "Most Expensive",
            most_exp,
            "Cancelled / Expired",
            f"{metrics.get('cancelled_count', 0)} / {metrics.get('expired_count', 0)}",
        ],
    ]
    summary_table = Table(summary_data, colWidths=[4.2 * cm, 4.8 * cm, 4.2 * cm, 4.8 * cm])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f8fafc")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(Spacer(1, 10))

    # Subscriptions table
    elements.append(Paragraph("Subscription Breakdown", section_style))
    sub_rows = [
        ["Service", "Category", "Billing", "Amount", "Monthly Eq.", "Next Due", "Status"]
    ]
    for s in subscriptions:
        sub_rows.append(
            [
                s.service_name[:22],
                (s.category.name if s.category else "Other")[:15],
                s.billing_frequency,
                f"{curr}{s.amount:,.2f}",
                f"{curr}{s.monthly_cost:,.2f}",
                s.next_payment_date.strftime("%Y-%m-%d") if s.next_payment_date else "-",
                s.status,
            ]
        )
    if len(sub_rows) == 1:
        sub_rows.append(["No subscriptions match filters", "-", "-", "-", "-", "-", "-"])

    sub_table = Table(
        sub_rows,
        colWidths=[3.6 * cm, 2.7 * cm, 2.3 * cm, 2.4 * cm, 2.5 * cm, 2.5 * cm, 2.0 * cm],
    )
    sub_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(sub_table)
    elements.append(Spacer(1, 10))

    # Recent Payment History table (up to 25 most recent)
    elements.append(Paragraph("Payment History Summary", section_style))
    pay_rows = [["Date", "Service", "Method", "Amount", "Status", "Ref"]]
    for p in payments[:25]:
        pay_rows.append(
            [
                p.payment_date.strftime("%Y-%m-%d") if p.payment_date else "-",
                (p.subscription.service_name if p.subscription else "N/A")[:24],
                p.payment_method[:16],
                f"{curr}{p.amount:,.2f}",
                p.payment_status,
                (p.transaction_ref or "-")[:18],
            ]
        )
    if len(pay_rows) == 1:
        pay_rows.append(["No payment records found", "-", "-", "-", "-", "-"])

    pay_table = Table(
        pay_rows,
        colWidths=[2.5 * cm, 4.5 * cm, 2.8 * cm, 2.6 * cm, 2.2 * cm, 3.4 * cm],
    )
    pay_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(pay_table)

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
