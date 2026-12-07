"""Builds the 2-page PDF report from the charts. Run capstone_mateourrea.py first.
Needs: pip install reportlab"""
import os
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Image, Spacer, KeepTogether

AUTHOR = "Mateo Urrea"          # ← put your name here
DATE = "December 2026"

os.chdir(os.path.dirname(os.path.abspath(__file__)))
ss = getSampleStyleSheet()
title = ParagraphStyle("t", parent=ss["Title"], fontSize=16, spaceAfter=2)
sub = ParagraphStyle("s", parent=ss["Normal"], fontSize=9, alignment=1, textColor="#555555")
h = ParagraphStyle("h", parent=ss["Heading2"], fontSize=11.5, spaceBefore=4, spaceAfter=1)
body = ParagraphStyle("b", parent=ss["Normal"], fontSize=9.5, leading=12.5, spaceAfter=3)


def chart(path, width=6.1):
    img = Image(path)
    img.drawHeight = width * inch * img.imageHeight / img.imageWidth
    img.drawWidth = width * inch
    return img


story = [
    Paragraph("Accounts Payable Ledger: Who Gets Paid Late, Where the Money Goes", title),
    Paragraph(f"ISM2411 Capstone &nbsp;·&nbsp; {AUTHOR} &nbsp;·&nbsp; {DATE}", sub),
    Spacer(1, 6),
    Paragraph(
        "<b>Data.</b> 5,000 vendor invoices from 2025 (16 vendors, 6 departments). Cleaning removed "
        "40 invoices entered twice, converted text amounts to numbers, merged 41 spellings of the 8 "
        "expense categories, rescued 46 dates typed in other formats (13 junk or impossible dates and 29 blanks stay missing), and set 3 placeholder "
        "<i>days_to_pay</i> values of 9,999 to missing. Result: <b>4,960 invoices, $20.30M gross "
        "invoiced, $0.19M in credit memos, $20.10M net spend.</b> "
        "<b>Questions:</b> (1) Which vendors and terms get paid late most often? "
        "(2) Which departments spend the most, and on what? (3) Does spending jump at the start or "
        "end of the year? (4) What did duplicate entries put at risk, and where do credit memos cluster?",
        body),

    KeepTogether([
        Paragraph("1. Net 15 vendors are paid late half the time", h),
        Paragraph(
            "Of 4,733 paid invoices, 35% were paid after the due date. Net 15 invoices were late "
            "<b>51%</b> of the time, vs <b>28%</b> for Net 30 and <b>26%</b> for Net 60. The company "
            "pays Net 15 bills in 19 days on average: it runs on a roughly monthly rhythm that a "
            "15-day deadline doesn't fit. All five Net 15 vendors top the chart. "
            "<b>Suncoast Travel Group</b> is the outlier: late on <b>67%</b> of 420 invoices, "
            "13.3 days late on average, vs 1–5 days for every other vendor.", body),
        chart("charts/q1_late_rate_by_vendor.png", 3.9),
    ]),

    KeepTogether([
        Paragraph("2. IT spends the most, almost all of it on software", h),
        Paragraph(
            "Information Technology is the biggest spender at <b>$4.93M (24.5%)</b> of net spend, and "
            "<b>65%</b> of that is Software. Marketing follows with $3.84M (19.1%), half of it ad "
            "spend. Consulting is the common thread elsewhere: <b>49%</b> of Finance's $3.29M and "
            "<b>67%</b> of HR's $1.83M. A further $0.36M (1.8%) has no department recorded.", body),
        chart("charts/q2_spend_by_department.png", 5.3),
    ]),

    KeepTogether([
        Paragraph("3. Spending jumps at both ends of the year, driven by software", h),
        Paragraph(
            "January net spend was <b>$2.83M, 71% above</b> the $1.65M monthly average; December was "
            "<b>$2.41M, 46% above</b>. No other month beat the average. Compared with a typical "
            "Feb–Nov month, Software accounts for <b>+$965K</b> of January's jump (annual renewals) "
            "and <b>+$425K</b> of December's, with Marketing adding <b>+$225K</b> in December "
            "(a year-end budget push). Q1 and Q4 together are 57% of the year's spend.", body),
        chart("charts/q3_monthly_spend.png", 5.0),
    ]),

    KeepTogether([
        Paragraph("4. $135K in duplicate entries; credits cluster in Travel and Equipment", h),
        Paragraph(
            "<b>40 invoices were entered twice</b>, worth <b>$135,057</b> (0.7% of gross invoiced); "
            "Redfern Equipment alone accounts for $36,604. Of the 133 credit memos ($194,450), "
            "Travel produced <b>37%</b> while making up only 18% of invoices, and Equipment produced "
            "<b>28%</b> on 12% of invoices, worth $102.5K, more than half of all credit dollars.",
            body),
        chart("charts/q4_credit_memos_by_category.png", 5.0),
    ]),

    Paragraph("Conclusion and recommendations", h),
    Paragraph(
        "Late payment is mainly a <b>terms problem, not a vendor problem</b>: AP misses Net 15 "
        "deadlines because its payment cycle is slower than 15 days. AP should either "
        "<b>renegotiate the five Net 15 vendors to Net 30</b> or add a weekly payment run for them, "
        "starting with Suncoast Travel Group, whose 13-day average delay risks late fees and a "
        "strained relationship with one of the company's two main travel providers. The company should also "
        "<b>block duplicate invoice numbers at entry</b> ($135K at risk in one year), require a "
        "department on every invoice, and budget January and December at about 1.5–1.7× a normal "
        "month so the software-renewal spike is planned cash, not a surprise.", body),
]

doc = SimpleDocTemplate("capstone_report.pdf", pagesize=letter, topMargin=0.5 * inch,
                        bottomMargin=0.5 * inch, leftMargin=0.7 * inch, rightMargin=0.7 * inch,
                        title="AP Ledger Capstone Report", author=AUTHOR)
doc.build(story)
print("Saved capstone_report.pdf")
