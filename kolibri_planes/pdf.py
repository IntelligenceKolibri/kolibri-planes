"""PDF del plan de negocio con la plantilla de Kolibri (logo, colores y Poppins).

Se puede generar en cualquier momento: lo que falta aparece como "Pendiente".
"""
import base64
import io
import os
import re
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

from .finance import build_plan, money
from .questions import SECTIONS, completeness, is_filled, visible_questions

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
NEG = colors.HexColor("#060606")
ORA = colors.HexColor("#F14821")
BG = colors.HexColor("#F6F2EE")
GRIS = colors.HexColor("#6B6B6B")
TX = colors.HexColor("#1E1E1E")
W, H = A4
M = 20 * mm
CW = W - 2 * M

_fonts_ready = False


def _register_fonts():
    global _fonts_ready
    if _fonts_ready:
        return
    f = os.path.join(ASSETS, "fonts")
    for name, file in [("P", "Poppins-Regular"), ("PB", "Poppins-Bold"), ("PM", "Poppins-Medium"), ("PI", "Poppins-Italic")]:
        pdfmetrics.registerFont(TTFont(name, os.path.join(f, file + ".ttf")))
    registerFontFamily("P", normal="P", bold="PB", italic="PI", boldItalic="PB")
    _fonts_ready = True


def _styles():
    def S(name, **k):
        base = dict(fontName="P", fontSize=9.6, leading=14.5, textColor=TX, spaceAfter=4, alignment=TA_LEFT)
        base.update(k)
        return ParagraphStyle(name, **base)
    return {
        "body": S("body"),
        "label": S("label", fontName="PM", fontSize=8.2, leading=11, textColor=GRIS, spaceAfter=1, spaceBefore=6),
        "pend": S("pend", fontName="PI", textColor=ORA),
        "h1": S("h1", fontName="PB", fontSize=17, leading=22, textColor=NEG, spaceBefore=10, spaceAfter=2, keepWithNext=1),
        "intro": S("intro", fontSize=9, textColor=GRIS, spaceAfter=6, keepWithNext=1),
        "small": S("small", fontSize=8, leading=11, textColor=GRIS),
    }


def _text(value) -> str:
    if isinstance(value, (list, tuple)):
        value = ", ".join(str(v) for v in value)
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return escape(str(value)).replace("\n", "<br/>")


def _valid_hex(c) -> bool:
    return bool(re.fullmatch(r"#[0-9A-Fa-f]{6}", str(c or "")))


def _client_logo(brand, max_w=60 * mm, max_h=28 * mm):
    b64 = (brand or {}).get("logo_b64")
    if not b64:
        return None
    try:
        raw = base64.b64decode(b64)
        w, h = ImageReader(io.BytesIO(raw)).getSize()
        k = min(max_w / w, max_h / h)
        return Image(io.BytesIO(raw), width=w * k, height=h * k, hAlign="LEFT")
    except Exception:
        return None


def _table(rows, widths, head=True):
    t = Table(rows, colWidths=widths, repeatRows=1 if head else 0)
    st = [("FONTNAME", (0, 0), (-1, -1), "P"), ("FONTSIZE", (0, 0), (-1, -1), 8.4),
          ("TEXTCOLOR", (0, 0), (-1, -1), TX), ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
          ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 5),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#DDD6CE"))]
    if head:
        st += [("BACKGROUND", (0, 0), (-1, 0), NEG), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTNAME", (0, 0), (-1, 0), "PB")]
    t.setStyle(TableStyle(st))
    return t


def build_pdf(biz: dict) -> bytes:
    """Devuelve los bytes del PDF para un negocio (dict con id, answers, brand)."""
    _register_fonts()
    st = _styles()
    a = biz.get("answers", {})
    brand = biz.get("brand", {}) or {}
    nombre = a.get("nombre_negocio") or "Tu negocio"
    avance = completeness(a)
    buf = io.BytesIO()
    today = date.today().strftime("%d/%m/%Y")

    def cover(c, d):
        c.saveState()
        c.setFillColor(NEG)
        c.rect(0, 0, W, H, fill=1, stroke=0)
        c.setFillColor(ORA)
        c.rect(M, H - 150 * mm, 22 * mm, 1.6 * mm, fill=1, stroke=0)
        c.drawImage(os.path.join(ASSETS, "logo_blanco.png"), M, H - 40 * mm, width=55 * mm, height=55 * mm * 367 / 1400, mask="auto")
        c.setFillColor(colors.white)
        c.setFont("PB", 34)
        c.drawString(M, H - 120 * mm, "Plan de negocio")
        c.setFont("PM", 18)
        c.setFillColor(ORA)
        c.drawString(M, H - 133 * mm, nombre[:48])
        c.setFont("P", 10)
        c.setFillColor(colors.HexColor("#CFCFCF"))
        c.drawString(M, H - 162 * mm, f"ID del negocio: {biz.get('id', '')}")
        c.drawString(M, H - 169 * mm, f"Generado el {today}  ·  Avance del cuestionario: {avance['pct']}%")
        if avance["pct"] < 100:
            c.drawString(M, H - 176 * mm, "Documento en construcción: lo que falta aparece como Pendiente.")
        c.setFont("P", 8)
        c.drawString(M, 14 * mm, "Intelligence Kolibri  ·  www.intelligencekolibri.com")
        c.restoreState()

    def inner(c, d):
        c.saveState()
        c.drawImage(os.path.join(ASSETS, "logo_negro.png"), M, H - 16 * mm, width=26 * mm, height=26 * mm * 367 / 1400, mask="auto")
        c.setFont("P", 8)
        c.setFillColor(GRIS)
        c.drawRightString(W - M, H - 13 * mm, f"Plan de negocio · {nombre[:40]}")
        c.setStrokeColor(colors.HexColor("#DDD6CE"))
        c.line(M, H - 19 * mm, W - M, H - 19 * mm)
        c.drawString(M, 12 * mm, f"Intelligence Kolibri · Confidencial · {biz.get('id', '')}")
        c.drawRightString(W - M, 12 * mm, f"Página {d.page - 1}")
        c.restoreState()

    doc = BaseDocTemplate(buf, pagesize=A4, title=f"Plan de negocio - {nombre}", author="Intelligence Kolibri")
    fr_cover = Frame(M, M, CW, H - 2 * M, id="c")
    fr_inner = Frame(M, 18 * mm, CW, H - 18 * mm - 26 * mm, id="i")
    doc.addPageTemplates([PageTemplate("cover", [fr_cover], onPage=cover), PageTemplate("inner", [fr_inner], onPage=inner)])

    s = [NextPageTemplate("inner"), PageBreak()]

    for sec in SECTIONS:
        head = [Paragraph(_text(sec.title), st["h1"]), Paragraph(_text(sec.intro), st["intro"])]
        for i, q in enumerate(visible_questions(sec, a)):
            v = a.get(q.key)
            block = [Paragraph(_text(q.label), st["label"])]
            block.append(Paragraph(_text(v), st["body"]) if is_filled(v) else Paragraph("Pendiente", st["pend"]))
            if i == 0:
                s.append(KeepTogether(head + block))  # el encabezado nunca queda solo al fondo de la página
            else:
                s.append(KeepTogether(block))

    # Identidad de marca del negocio
    logo = _client_logo(brand)
    s.append(KeepTogether([Paragraph("Identidad de marca", st["h1"]),
                           Paragraph("Logotipo y paleta de colores del negocio.", st["intro"]),
                           Paragraph("Logotipo", st["label"]),
                           logo if logo else Paragraph("Pendiente", st["pend"])]))
    palette_label = Paragraph("Paleta de colores", st["label"])
    palette = [c for c in (brand.get("colors") or []) if _valid_hex(c)]
    if palette:
        cells = [[""] * len(palette), [Paragraph(c.upper(), st["small"]) for c in palette]]
        t = Table(cells, colWidths=[24 * mm] * len(palette), rowHeights=[14 * mm, 6 * mm], hAlign="LEFT")
        t.setStyle(TableStyle([("BACKGROUND", (i, 0), (i, 0), colors.HexColor(c)) for i, c in enumerate(palette)]
                              + [("BOX", (i, 0), (i, 0), 0.4, colors.HexColor("#DDD6CE")) for i in range(len(palette))]))
        s.append(KeepTogether([palette_label, t]))
    else:
        s.append(KeepTogether([palette_label, Paragraph("Pendiente", st["pend"])]))

    # Plan financiero
    plan = build_plan(a)
    s.append(Paragraph("Plan financiero", st["h1"]))
    if not plan.ready:
        s.append(Paragraph(f"Proyección a {plan.years} años. Faltan datos para calcularla:", st["intro"]))
        for m in plan.missing:
            s.append(Paragraph("• " + _text(m), st["pend"]))
    else:
        s.append(Paragraph(f"Proyección a {plan.years} años, antes de impuestos, con los supuestos que capturaste. "
                           "Son estimaciones: se actualizan al cambiar tus respuestas.", st["intro"]))
        kp = [["Indicador", "Valor"],
              ["Margen por venta", f"{plan.margin_pct}%"],
              ["Ventas al mes para cubrir gastos (punto de equilibrio)",
               f"{plan.break_even_units:,.0f}" if plan.break_even_units else "No se alcanza con estos precios"],
              ["Mes en que recuperas la inversión", f"Mes {plan.payback_month}" if plan.payback_month else f"No en {plan.years} años"]]
        s.append(_table(kp, [CW * 0.68, CW * 0.32]))
        s.append(Spacer(1, 8))
        rows = [["Año", "Ventas", "Ingresos", "Costo directo", "Gastos fijos", "Utilidad", "Acumulado"]]
        for r in plan.annual:
            rows.append([str(r["anio"]), f"{r['ventas']:,.0f}", money(r["ingresos"]), money(r["costo_variable"]),
                         money(r["gastos_fijos"]), money(r["utilidad"]), money(r["acumulado"])])
        s.append(_table(rows, [CW * 0.08] + [CW * 0.152] * 6))
        s.append(Paragraph("El acumulado ya descuenta la inversión inicial.", st["small"]))

    doc.build(s)
    return buf.getvalue()
