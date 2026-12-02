"""Rendiconto economico annuale in PDF (tutta la parrocchia o una sola cassa)."""
from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import Optional

from fastapi import APIRouter, Depends, Query
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app import models
from app.auth import get_current_user
from app.database import get_db
from app.permessi import chiesa_utente
from app.routers.conti import (
    G, M, conti_visibili, nome_cassa, nomi_chiese, situazione,
)
from app.routers.pdf import BLU, GRAY, _fmt, _get_config, _pdf_response, _styles

router = APIRouter(prefix="/pdf", tags=["pdf"])

GRIGIO_CHIARO = colors.HexColor("#f3f4f6")


def eur(v) -> str:
    v = Decimal(str(v or 0))
    s = f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"−{s} €" if v < 0 else f"{s} €"


def _tabella(righe, larghezze, totale=False, intestazione=True, importi_da=1):
    t = Table(righe, colWidths=larghezze, repeatRows=1 if intestazione else 0)
    stile = [
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (importi_da, 0), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#e5e7eb")),
    ]
    if intestazione:
        stile += [("BACKGROUND", (0, 0), (-1, 0), BLU), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                  ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]
    if totale:
        stile += [("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("BACKGROUND", (0, -1), (-1, -1), GRIGIO_CHIARO)]
    t.setStyle(TableStyle(stile))
    return t


def _per_categoria(db: Session, movimenti, tipo: str):
    totali: dict = {}
    for m in movimenti:
        if m.tipo != tipo:
            continue
        totali[m.categoria_id] = totali.get(m.categoria_id, Decimal("0")) + Decimal(str(m.importo))
    nomi = {c.id: c.nome for c in db.query(models.CategoriaContabile).all()}
    righe = sorted(((nomi.get(k, "Senza categoria") if k else "Senza categoria", v) for k, v in totali.items()),
                   key=lambda x: -x[1])
    return righe, sum(totali.values(), Decimal("0"))


@router.get("/rendiconto")
def pdf_rendiconto(
    anno: Optional[int] = Query(None),
    cassa: Optional[str] = Query(None, description="'parrocchia' o id della chiesa; vuoto = tutta la parrocchia"),
    inline: bool = Query(True),
    db: Session = Depends(get_db),
    utente: models.Utente = Depends(get_current_user),
):
    anno = anno or date.today().year
    cid = chiesa_utente(utente)
    if cid is not None:
        cassa = str(cid)
    conti = conti_visibili(db, utente, cassa)
    sit = situazione(db, anno, conti)
    ids = [c.id for c in conti]
    inizio, fine = date(anno, 1, 1), date(anno + 1, 1, 1)
    movimenti = db.query(M).filter(M.conto_id.in_(ids), M.data >= inizio, M.data < fine).all() if ids else []
    giroconti = (db.query(G).filter(G.data >= inizio, G.data < fine)
                 .filter((G.conto_da_id.in_(ids)) | (G.conto_a_id.in_(ids))).order_by(G.data).all()) if ids else []

    config = _get_config(db)
    chiese = nomi_chiese(db)
    chiusura = db.get(models.ChiusuraAnno, anno)
    if cassa == "parrocchia":
        ambito = CASSA = "Cassa della parrocchia"
    elif cassa and cassa.isdigit():
        ambito = CASSA = nome_cassa(int(cassa), chiese)
    else:
        ambito, CASSA = "Tutta la parrocchia (tutte le casse)", None

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                            topMargin=1.6 * cm, bottomMargin=1.6 * cm,
                            title=f"Rendiconto {anno}")
    s = _styles()
    sez = ParagraphStyle("Sez", fontSize=11, fontName="Helvetica-Bold", textColor=BLU, spaceBefore=12, spaceAfter=5)
    nota = ParagraphStyle("Nota", fontSize=8, fontName="Helvetica", textColor=GRAY, spaceBefore=3)
    st = []
    st.append(Paragraph(config.nome or "Parrocchia", s["nome"]))
    if config.diocesi:
        st.append(Paragraph(f"Diocesi di {config.diocesi}", s["sub"]))
    if config.citta:
        st.append(Paragraph(config.citta, s["sub"]))
    st.append(Spacer(1, 0.2 * cm))
    st.append(HRFlowable(width="100%", thickness=1.5, color=BLU))
    st.append(Paragraph(f"RENDICONTO ECONOMICO {anno}", s["titolo"]))
    stato = (f"Anno chiuso il {chiusura.chiuso_il:%d/%m/%Y}" + (f" da {chiusura.chiuso_da}" if chiusura.chiuso_da else "")
             if chiusura else "Anno aperto: dati provvisori")
    st.append(Paragraph(f"{ambito} — periodo 1/1/{anno} – 31/12/{anno} — {stato}", s["sub"]))
    st.append(Spacer(1, 0.3 * cm))

    # 1. Situazione dei conti
    tot = sit["totali"]
    st.append(Paragraph("1. Situazione dei conti", sez))
    righe = [["Conto", "Riporto 1/1", "Entrate", "Uscite", "Giroconti", "Saldo 31/12"]]
    for c in sit["casse"]:
        if CASSA is None:
            righe.append([Paragraph(f"<b>{c['cassa']}</b>", s["sig_l"]), "", "", "", "", ""])
        for k in c["conti"]:
            riporto = k["riporto"] + k["apertura"]
            righe.append([("   " if CASSA is None else "") + k["nome"], eur(riporto), eur(k["entrate"]),
                          eur(k["uscite"]), eur(k["giro_in"] - k["giro_out"]), eur(k["saldo_finale"])])
    righe.append(["Totale", eur(tot["riporto"] + tot["apertura"]), eur(tot["entrate"]), eur(tot["uscite"]),
                  eur(tot["giro_in"] - tot["giro_out"]), eur(tot["saldo_finale"])])
    st.append(_tabella(righe, [5.4 * cm, 2.4 * cm, 2.3 * cm, 2.3 * cm, 2.2 * cm, 2.6 * cm], totale=True))
    st.append(Paragraph("Il riporto comprende il saldo iniziale dei conti aperti durante l'anno. "
                        "I giroconti spostano denaro tra conti: non sono entrate né uscite e, "
                        "per tutta la parrocchia, si compensano.", nota))

    # 2-3. Entrate e uscite per categoria
    for num, tipo, titolo in ((2, "entrata", "Entrate per categoria"), (3, "uscita", "Uscite per categoria")):
        st.append(Paragraph(f"{num}. {titolo}", sez))
        voci, totale = _per_categoria(db, movimenti, tipo)
        righe = [["Categoria", "Importo"]] + [[n, eur(v)] for n, v in voci] + [["Totale", eur(totale)]]
        if not voci:
            righe = [["Categoria", "Importo"], ["Nessun movimento", "—"], ["Totale", eur(0)]]
        st.append(_tabella(righe, [13 * cm, 4.2 * cm], totale=True))

    # 4. Risultato
    st.append(Paragraph("4. Risultato di gestione", sez))
    risultato = tot["entrate"] - tot["uscite"]
    st.append(_tabella([
        ["Totale entrate", eur(tot["entrate"])],
        ["Totale uscite", eur(tot["uscite"])],
        ["Avanzo" if risultato >= 0 else "Disavanzo", eur(risultato)],
    ], [13 * cm, 4.2 * cm], totale=True, intestazione=False))

    # 5. Giroconti
    st.append(Paragraph("5. Giroconti", sez))
    if giroconti:
        conti_tutti = {c.id: c for c in db.query(models.ContoFinanziario).all()}

        def nc(i):
            c = conti_tutti.get(i)
            return f"{nome_cassa(c.chiesa_id, chiese)} – {c.nome}" if c else "?"
        righe = [["Data", "Da", "A", "Importo"]] + [
            [f"{g.data:%d/%m/%Y}", Paragraph(nc(g.conto_da_id), nota), Paragraph(nc(g.conto_a_id), nota), eur(g.importo)]
            for g in giroconti]
        st.append(_tabella(righe, [2.2 * cm, 6.2 * cm, 6.2 * cm, 2.6 * cm], importi_da=3))
    else:
        st.append(Paragraph("Nessun giroconto nell'anno.", nota))

    # Firme
    st.append(Spacer(1, 1.2 * cm))
    firme = Table([
        [Paragraph(f"{config.citta or ''}, {_fmt(date.today())}", s["sig_l"]), Paragraph("L'Economo", s["sig_r"]),
         Paragraph("Il Parroco", s["sig_r"])],
        ["", Paragraph("____________________", s["sig_r"]), Paragraph("____________________", s["sig_r"])],
        ["", "", Paragraph(f"<b>{config.parroco}</b>", s["sig_r"]) if config.parroco else ""],
    ], colWidths=["34%", "33%", "33%"])
    st.append(firme)

    doc.build(st)
    buf.seek(0)
    suffisso = "parrocchia" if cassa == "parrocchia" else (f"chiesa{cassa}" if cassa else "completo")
    return _pdf_response(buf, f"rendiconto_{anno}_{suffisso}.pdf", inline)
