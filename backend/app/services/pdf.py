"""Trip plan PDF. Uses DejaVu for the rupee sign when installed, else plain 'Rs'."""

import io
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas_plan import FinalizeRequest, FinalizeResponse

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
SAFFRON, GREEN, INK = colors.HexColor("#e8751a"), colors.HexColor("#138808"), colors.HexColor("#2b1d12")


def _fonts() -> tuple[str, str, str]:
    regular, bold = FONT_DIR / "DejaVuSans.ttf", FONT_DIR / "DejaVuSans-Bold.ttf"
    if regular.exists() and bold.exists():
        pdfmetrics.registerFont(TTFont("DV", str(regular)))
        pdfmetrics.registerFont(TTFont("DV-B", str(bold)))
        return "DV", "DV-B", "₹"
    return "Helvetica", "Helvetica-Bold", "Rs "


def inr(value: int, sign: str) -> str:
    """Indian digit grouping: 12,34,567."""
    s = str(abs(value))
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return sign + ",".join([*groups, tail])


def _range(lo: int, hi: int, sign: str) -> str:
    return inr(lo, sign) if lo == hi else f"{inr(lo, sign)} to {inr(hi, sign)}"


def build_pdf(req: FinalizeRequest, plan: FinalizeResponse) -> bytes:
    font, bold, sign = _fonts()
    h1 = ParagraphStyle("h1", fontName=bold, fontSize=22, textColor=SAFFRON, leading=28)
    h2 = ParagraphStyle("h2", fontName=bold, fontSize=13, textColor=GREEN, spaceBefore=12, spaceAfter=4)
    body = ParagraphStyle("b", fontName=font, fontSize=9.5, textColor=INK, leading=13)
    small = ParagraphStyle("s", parent=body, fontSize=8, textColor=colors.HexColor("#7a6a58"))

    def esc(t: str) -> str:
        return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    story: list = [
        Paragraph(esc(f"{req.origin.name} to {req.destination.name}"), h1),
        Paragraph(f"{req.days} days · {req.travelers} traveller(s) · "
                  f"budget {inr(req.budget, sign)} · {req.tier} style", body),
        Spacer(1, 6),
    ]
    b = req.brief
    if b and b.overview:
        story += [Paragraph("The trip", h2), Paragraph(esc(b.overview), body)]
        for label, text in (("Best time to go", b.best_time), ("Getting around", b.getting_around)):
            if text:
                story.append(Paragraph(f"<b>{label}</b>: {esc(text)}", body))
        for title, items in (("Food to try", b.food), ("Tips", b.tips)):
            if items:
                story.append(Paragraph(title, h2))
                story += [Paragraph(f"• {esc(item)}", body) for item in items]
    story.append(Paragraph("How we are going", h2))
    if req.transport:
        t = req.transport
        story.append(Paragraph(esc(
            f"{t.label}: about {t.hours} h each way, {_range(t.per_person_min, t.per_person_max, sign)}"
            f" per person one way. {t.note}"), body))
    else:
        story.append(Paragraph("Not chosen yet.", body))
    story.append(Paragraph("Where we are staying", h2))
    if req.stay:
        s = req.stay
        stars = f", {s.stars} star" if s.stars else ""
        # A link, not the raw URL: the long Maps URL broke across lines and stopped working.
        story.append(Paragraph(esc(
            f"{s.name} ({s.kind}{stars}), {_range(s.per_night_min, s.per_night_max, sign)} per room per night, "
            f"{s.rooms} room(s). ") + f'<a href="{esc(s.maps_url)}" color="#138808"><u>Open in Google Maps</u></a>',
            body))
    else:
        story.append(Paragraph("Not chosen yet.", body))

    story.append(Paragraph("Day by day", h2))
    for d in plan.days:
        names = "; ".join(esc(p.name) for p in d.places) or "Free day: rest, food walks, local markets."
        story.append(Paragraph(f"<b>Day {d.day}</b>: {names}", body))
        story.append(Spacer(1, 3))

    story.append(Paragraph("Approximate cost", h2))
    rows = [[Paragraph(esc(c.label), body), Paragraph(_range(c.min, c.max, sign), body)] for c in plan.costs]
    rows.append([Paragraph("<b>Total</b>", body), Paragraph(f"<b>{_range(plan.total_min, plan.total_max, sign)}</b>", body)])
    table = Table(rows, colWidths=[110 * mm, 60 * mm])
    table.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#e5d3b8")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#fff1de")),
    ]))
    story += [table, Spacer(1, 4)]
    verdict = {"within": "Within your budget.", "tight": "Could cross your budget at the top of the range.",
               "over": "Over your budget. Pick a cheaper stay or transport."}[plan.verdict]
    story.append(Paragraph(esc(verdict), body))
    story += [Spacer(1, 10), Paragraph(
        "Prices are estimates from per-km and per-tier tables, sometimes averaged with an AI estimate, not live "
        "fares. Stays and places come from Foursquare and Wikipedia. "
        + ("The trip notes are AI-written. " if b and b.overview else "")
        + "Check current rates before booking.", small)]

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                      topMargin=16 * mm, bottomMargin=16 * mm, title="Trip plan").build(story)
    return buf.getvalue()
