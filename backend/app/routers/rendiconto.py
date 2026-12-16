"""Rendiconto amministrativo annuale (modulo diocesano) e stampa mensile in PDF.

Il rendiconto segue il modello dell'Arcidiocesi di Agrigento: riepilogo con
avanzo/disavanzo dell'esercizio precedente, entrate (voci 1-17), uscite
(voci 18-42), note integrative (depositi, titoli, crediti, debiti) e spazio
per le osservazioni del revisore. Le categorie contabili sono collegate alle
voci con ``voce_rendiconto``; quelle non collegate vanno in "Altre entrate" /
"Altre spese". I giroconti da o verso conti fuori dal rendiconto (es. una
chiesa che versa alla parrocchia) sono partite di giro (17 / 42).
"""
import json
from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)
from sqlalchemy.orm import Session

from app import models
from app.auth import get_current_user
from app.database import get_db
from app.permessi import chiesa_utente
from app.rendiconto_voci import ALTRE, TRASFERIMENTI, VOCE
from app.routers.conti import G, M, conti_visibili, nome_cassa, nomi_chiese, periodo, situazione
from app.routers.pdf import BLU, GRAY, _get_config, _pdf_response

router = APIRouter(prefix="/pdf", tags=["pdf"])

ZERO = Decimal("0")
GRIGIO = colors.HexColor("#f3f4f6")
LINEA = colors.HexColor("#d1d5db")
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre"]


def eur(v, vuoto_se_zero: bool = False) -> str:
    v = Decimal(str(v or 0))
    if vuoto_se_zero and v == 0:
        return ""
    s = f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"-{s}" if v < 0 else s


def _st(nome, **kw):
    base = dict(fontName="Helvetica", fontSize=9, leading=11.5)
    base.update(kw)
    return ParagraphStyle(nome, **base)


S = {
    "diocesi": _st("Dioc", fontName="Helvetica-Bold", fontSize=15, alignment=TA_CENTER, textColor=BLU, leading=19),
    "titolo": _st("Tit", fontName="Helvetica-Bold", fontSize=13, alignment=TA_CENTER, spaceBefore=6, leading=17),
    "centro": _st("Cen", fontSize=10, alignment=TA_CENTER, leading=15),
    "sez": _st("Sez", fontName="Helvetica-Bold", fontSize=11, textColor=BLU, spaceBefore=8, spaceAfter=4),
    "cella": _st("Cel"),
    "cella_b": _st("CelB", fontName="Helvetica-Bold"),
    "piccolo": _st("Pic", fontSize=7.5, leading=9.5, textColor=GRAY),
    "nb": _st("NB", fontSize=8, leading=10.5),
    "firma": _st("Fir", fontSize=9, alignment=TA_CENTER),
    "dx": _st("Dx", alignment=TA_RIGHT),
    "sx": _st("Sx", alignment=TA_LEFT),
}


def _campo(valore, larghezza: int = 30) -> str:
    """Valore in grassetto, o una riga da compilare a mano."""
    v = (str(valore).strip() if valore not in (None, "") else "")
    return f"<b>{_esc(v)}</b>" if v else "_" * larghezza


def _esc(t: str) -> str:
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _data_it(d) -> str:
    return f"{d:%d/%m/%Y}" if d else ""


def _lista(raw) -> list:
    try:
        righe = json.loads(raw) if raw else []
    except ValueError:
        return []
    return [{"descrizione": r.get("descrizione") or "", "importo": Decimal(str(r.get("importo") or 0))}
            for r in righe if isinstance(r, dict)]


# ── dati del rendiconto ───────────────────────────────────────────────────────

def _ente(db: Session, cassa: Optional[str]) -> dict:
    """Intestazione e dati "fuori cassa" dell'ente del rendiconto."""
    config = _get_config(db)
    chiesa = db.get(models.Chiesa, int(cassa)) if cassa and cassa.isdigit() else None
    if chiesa is not None:
        return {
            "nome": chiesa.nome, "comune": chiesa.citta or config.citta,
            "codice_fiscale": chiesa.codice_fiscale or config.codice_fiscale,
            "cpae_data": chiesa.cpae_data, "cpae_verbale": chiesa.cpae_verbale,
            "firmatario": chiesa.rettore or config.parroco,
            "crediti": _lista(chiesa.crediti), "debiti": _lista(chiesa.debiti), "titoli": _lista(chiesa.titoli),
        }
    ente = {
        "nome": config.nome, "comune": config.citta, "codice_fiscale": config.codice_fiscale,
        "cpae_data": config.cpae_data, "cpae_verbale": config.cpae_verbale, "firmatario": config.parroco,
        "crediti": _lista(config.crediti), "debiti": _lista(config.debiti), "titoli": _lista(config.titoli),
    }
    if not cassa:  # tutta la parrocchia: anche crediti, debiti e titoli delle chiese
        for c in db.query(models.Chiesa).order_by(models.Chiesa.ordine, models.Chiesa.nome).all():
            for k in ("crediti", "debiti", "titoli"):
                ente[k] += [{**r, "descrizione": f"{r['descrizione']} ({c.nome})"} for r in _lista(getattr(c, k))]
    return ente


def calcola_rendiconto(db: Session, utente, anno: int, cassa: Optional[str]) -> dict:
    conti = conti_visibili(db, utente, cassa)
    ids = {c.id for c in conti}
    inizio, fine = periodo(anno)
    sit = situazione(db, anno, conti)
    cat = {c.id: c for c in db.query(models.CategoriaContabile).all()}
    # importi per voce, con il dettaglio per categoria
    voci: dict = {codice: {} for codice in VOCE}

    def aggiungi(codice, dettaglio, importo):
        voci[codice][dettaglio] = voci[codice].get(dettaglio, ZERO) + Decimal(str(importo))

    movimenti = db.query(M).filter(M.conto_id.in_(ids), M.data >= inizio, M.data < fine).all() if ids else []
    for m in movimenti:
        c = cat.get(m.categoria_id)
        codice = c.voce_rendiconto if c and c.voce_rendiconto in VOCE and VOCE[c.voce_rendiconto]["tipo"] == m.tipo \
            else ALTRE[m.tipo]
        aggiungi(codice, c.nome if c else "Senza categoria", m.importo)

    # giroconti con conti fuori dal rendiconto: partite di giro
    if ids:
        chiese = nomi_chiese(db)
        tutti = {c.id: c for c in db.query(models.ContoFinanziario).all()}

        def nome(i):
            c = tutti.get(i)
            return f"{nome_cassa(c.chiesa_id, chiese)} - {c.nome}" if c else "altro conto"
        for g in db.query(G).filter(G.data >= inizio, G.data < fine).all():
            da, a = g.conto_da_id in ids, g.conto_a_id in ids
            if a and not da:
                aggiungi(TRASFERIMENTI["entrata"], f"Trasferimenti da {nome(g.conto_da_id)}", g.importo)
            elif da and not a:
                aggiungi(TRASFERIMENTI["uscita"], f"Trasferimenti a {nome(g.conto_a_id)}", g.importo)

    tot = {k: sum(voci[k].values(), ZERO) for k in voci}

    def somma(tipo, sezione=None):
        return sum((tot[k] for k, v in VOCE.items() if v["tipo"] == tipo and (sezione is None or v["sezione"] == sezione)),
                   ZERO)
    entrate, uscite = somma("entrata"), somma("uscita")
    riporto = sit["totali"]["riporto"] + sit["totali"]["apertura"]
    tot_e = entrate + max(riporto, ZERO)
    tot_u = uscite + max(-riporto, ZERO)
    contanti = sum((k["saldo_finale"] for c in sit["casse"] for k in c["conti"] if k["tipo"] == "contanti"), ZERO)
    depositi = sum((k["saldo_finale"] for c in sit["casse"] for k in c["conti"] if k["tipo"] != "contanti"), ZERO)
    return {
        "anno": anno, "voci": voci, "tot": tot, "sit": sit,
        "entrate_ord": somma("entrata", "ord"), "entrate_giro": somma("entrata", "giro"),
        "uscite_ord": somma("uscita", "ord"), "uscite_giro": somma("uscita", "giro"),
        "entrate": entrate, "uscite": uscite, "riporto": riporto,
        "totale_entrate": tot_e, "totale_uscite": tot_u, "risultato": tot_e - tot_u,
        "contanti": contanti, "depositi": depositi,
        "collette": sum((tot[k] for k in VOCE if k.startswith("E16")), ZERO),
    }


# ── PDF del rendiconto ────────────────────────────────────────────────────────

def _intestazione_diocesi(config) -> str:
    d = (config.diocesi or "").strip()
    if not d:
        return "ARCIDIOCESI DI AGRIGENTO"
    return d.upper() if "DIOCESI" in d.upper() else f"DIOCESI DI {d.upper()}"


def _tabella_voci(righe, stili_extra=()):
    t = Table(righe, colWidths=[1.2 * cm, 12.6 * cm, 3.6 * cm])
    stile = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (2, 0), (2, -1), "RIGHT"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, LINEA),
        ("BOX", (2, 0), (2, -1), 0.4, LINEA),
    ]
    t.setStyle(TableStyle(stile + list(stili_extra)))
    return t


def _righe_voce(r, codice, num=None, testo=None, dettaglio=False):
    """Riga della voce e, se serve, le righe di dettaglio per categoria."""
    v = VOCE[codice]
    righe = [[num if num is not None else f"{v['numero']}.", Paragraph(_esc((testo or v["testo"]).upper()), S["cella"]),
              eur(r["tot"][codice], True)]]
    det = r["voci"][codice]
    if det and (dettaglio or len(det) > 1):
        for i, (nome, imp) in enumerate(sorted(det.items(), key=lambda x: -x[1]), 1):
            righe.append(["", Paragraph(f"&nbsp;&nbsp;&nbsp;{i}) {_esc(nome)}", S["piccolo"]), eur(imp)])
    return righe


def _sezione(titolo):
    return [["", Paragraph(f"<b>{titolo}</b>", S["cella_b"]), ""]]


def _pagina_entrate(r) -> list:
    righe, stili = [], []

    def tot(etichetta, valore, forte=False):
        righe.append(["", Paragraph(f"<b>{etichetta}</b>", S["dx"]), eur(valore)])
        i = len(righe) - 1
        stili.extend([("FONTNAME", (2, i), (2, i), "Helvetica-Bold"), ("BACKGROUND", (0, i), (-1, i), GRIGIO)])
        if forte:
            stili.append(("LINEABOVE", (0, i), (-1, i), 1, BLU))

    righe += _sezione("I. ENTRATE")
    for codice in ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8"):
        righe += _righe_voce(r, codice)
    righe += _righe_voce(r, "E9", testo="Altre entrate", dettaglio=True)
    righe += _righe_voce(r, "E10")
    righe += _righe_voce(r, "E11", dettaglio=True)
    for codice in ("E12", "E13", "E14"):
        righe += _righe_voce(r, codice)
    tot("Totale entrate (I)", r["entrate_ord"])
    righe += _sezione("II. PARTITE DI GIRO")
    righe += _righe_voce(r, "E15")
    righe.append(["16.", Paragraph("<b>COLLETTE NAZIONALI E DIOCESANE:</b>", S["cella"]), ""])
    for n in range(1, 10):
        codice = f"E16.{n}"
        righe.append(["", Paragraph(f"&nbsp;&nbsp;{n}. {_esc(VOCE[codice]['testo'].upper())}", S["cella"]),
                      eur(r["tot"][codice], True)])
    altre = sorted(r["voci"]["E16"].items(), key=lambda x: -x[1]) or [("", ZERO), ("", ZERO)]
    for i, (nome, imp) in enumerate(altre, 10):
        righe.append(["", Paragraph(f"&nbsp;&nbsp;{i}. {_esc(nome.upper()) or '_' * 40}", S["cella"]), eur(imp, True)])
    tot("TOTALE COLLETTE", r["collette"])
    righe += _righe_voce(r, "E17", testo="Altre partite di giro (da specificare)", dettaglio=True)
    tot("Totale partite di giro (II)", r["entrate_giro"])
    tot("TOTALE GENERALE ENTRATE", r["entrate"], forte=True)
    return [Paragraph("ENTRATE", S["titolo"]), Spacer(1, 0.25 * cm), _tabella_voci(righe, stili)]


def _pagina_uscite(r) -> list:
    righe, stili = [], []

    def tot(etichetta, valore, forte=False):
        righe.append(["", Paragraph(f"<b>{etichetta}</b>", S["dx"]), eur(valore)])
        i = len(righe) - 1
        stili.extend([("FONTNAME", (2, i), (2, i), "Helvetica-Bold"), ("BACKGROUND", (0, i), (-1, i), GRIGIO)])
        if forte:
            stili.append(("LINEABOVE", (0, i), (-1, i), 1, BLU))

    righe += _sezione("I. USCITE")
    for n in range(18, 40):
        codice = f"U{n}"
        righe += _righe_voce(r, codice, dettaglio=codice == "U32")
    tot("Totale uscite (I)", r["uscite_ord"])
    righe += _sezione("II. PARTITE DI GIRO")
    righe += _righe_voce(r, "U40")
    righe += _righe_voce(r, "U41")
    righe += _righe_voce(r, "U42", testo="Altre partite di giro (da specificare)", dettaglio=True)
    tot("Totale partite di giro (II)", r["uscite_giro"])
    tot("TOTALE GENERALE USCITE", r["uscite"], forte=True)
    return [Paragraph("USCITE", S["titolo"]), Spacer(1, 0.25 * cm), _tabella_voci(righe, stili)]


def _pagina_riepilogo(r, ente, config, chiusura, ambito) -> list:
    st = [
        Paragraph(_intestazione_diocesi(config), S["diocesi"]),
        Spacer(1, 0.5 * cm),
        Paragraph("RENDICONTO AMMINISTRATIVO", S["titolo"]),
        Spacer(1, 0.4 * cm),
        Paragraph(f"dell'Ente Ecclesiastico {_campo(ente['nome'], 45)}", S["centro"]),
        Paragraph(f"con sede nel comune di {_campo(ente['comune'], 30)}", S["centro"]),
        Paragraph(f"per l'anno <b>{r['anno']}</b>", S["centro"]),
        Paragraph(f"approvato dal C.P.A.E. in data {_campo(_data_it(ente['cpae_data']), 14)} "
                  f"verbale n. {_campo(ente['cpae_verbale'], 8)}", S["centro"]),
        Paragraph(f"Codice Fiscale dell'Ente {_campo(ente['codice_fiscale'], 22)}", S["centro"]),
        Spacer(1, 0.15 * cm),
        Paragraph(f"{_esc(ambito)}" + ("" if chiusura else " - anno non ancora chiuso: dati provvisori"),
                  _st("Amb", fontSize=8, alignment=TA_CENTER, textColor=GRAY)),
        Spacer(1, 0.5 * cm),
        Paragraph("RIEPILOGO", S["sez"]),
    ]
    avanzo_prec = max(r["riporto"], ZERO)
    disav_prec = max(-r["riporto"], ZERO)
    ris = r["risultato"]
    righe = [
        ["Entrate", eur(r["entrate"]), "Uscite", eur(r["uscite"])],
        ["Avanzo Esercizio Precedente", eur(avanzo_prec), "Disavanzo Esercizio Precedente", eur(disav_prec)],
        ["Totale Entrate", eur(r["totale_entrate"]), "Totale Uscite", eur(r["totale_uscite"])],
        ["Disavanzo", eur(max(-ris, ZERO)), "Avanzo", eur(max(ris, ZERO))],
        ["Cassa Contante", eur(r["contanti"]), "Saldo Depositi", eur(r["depositi"])],
    ]
    t = Table([[a, f"€ {b}", c, f"€ {d}"] for a, b, c, d in righe],
              colWidths=[5.1 * cm, 3.3 * cm, 5.7 * cm, 3.3 * cm])
    t.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"), ("ALIGN", (3, 0), (3, -1), "RIGHT"),
        ("BOX", (0, 0), (1, -1), 0.6, BLU), ("BOX", (2, 0), (3, -1), 0.6, BLU),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, LINEA),
        ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"), ("BACKGROUND", (0, 2), (-1, 2), GRIGIO),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    st.append(t)
    st.append(Spacer(1, 0.5 * cm))
    fc = Table([
        ["Fuori cassa:", "CREDITI", f"€ {eur(sum((x['importo'] for x in ente['crediti']), ZERO))}"],
        ["", "DEBITI", f"€ {eur(sum((x['importo'] for x in ente['debiti']), ZERO))}"],
        ["", "TITOLI", f"€ {eur(sum((x['importo'] for x in ente['titoli']), ZERO))}"],
    ], colWidths=[3 * cm, 3 * cm, 3.6 * cm])
    fc.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9.5), ("ALIGN", (2, 0), (2, -1), "RIGHT"),
        ("FONTNAME", (0, 0), (0, 0), "Helvetica-Bold"),
        ("BOX", (1, 0), (2, -1), 0.6, BLU), ("INNERGRID", (1, 0), (2, -1), 0.25, LINEA),
    ]))
    st.append(fc)
    st.append(Spacer(1, 0.7 * cm))
    membri = [[Paragraph("_" * 32, S["firma"]), Paragraph("_" * 32, S["firma"])] for _ in range(3)]
    firme = Table([
        [Paragraph(f"Data {_campo('', 14)}", S["sx"]), Paragraph("BOLLO", S["firma"]),
         Paragraph("Il Parroco o Rettore", S["firma"])],
        ["", "", Paragraph("_" * 30, S["firma"])],
        ["", "", Paragraph(_esc(ente["firmatario"] or ""), S["firma"])],
    ], colWidths=[5.8 * cm, 4 * cm, 7.4 * cm], rowHeights=[0.6 * cm, 0.9 * cm, 0.5 * cm])
    st.append(firme)
    st.append(Spacer(1, 0.4 * cm))
    st.append(Paragraph("I membri del Consiglio Parrocchiale Affari Economici", S["firma"]))
    st.append(Spacer(1, 0.2 * cm))
    t = Table(membri, colWidths=[8.6 * cm, 8.6 * cm], rowHeights=[0.9 * cm] * 3)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM")]))
    st.append(t)
    st.append(Spacer(1, 0.6 * cm))
    curia = " - Curia Arcivescovile - Agrigento" if "AGRIGENTO" in _intestazione_diocesi(config) else ""
    st.append(Paragraph(
        "<b>N.B.:</b> Il Rendiconto deve essere presentato, in duplice copia, entro il 31 Marzo di ogni anno "
        f"all'Ordinario Diocesano tramite il Consiglio Diocesano per gli Affari Economici{curia}. "
        "(Can. 1284 §2 n. 8 - Can. 1287 del Codice di Diritto Canonico).", S["nb"]))
    return st


def _dettaglio(titolo, nota, righe, colonne=("Descrizione", "Importo")):
    corpo = [[Paragraph(f"<b>{titolo}</b><br/><font size=7.5 color='#6b7280'>{nota}</font>", S["cella"]), ""]]
    corpo.append([Paragraph(f"<i>{colonne[0]}</i>", S["piccolo"]), Paragraph(f"<i>{colonne[1]}</i>", S["piccolo"])])
    elenco = righe or []
    for i, (desc, imp) in enumerate(elenco, 1):
        corpo.append([Paragraph(f"{i}. {_esc(desc)}", S["cella"]), f"€ {eur(imp)}"])
    for i in range(len(elenco) + 1, 4):
        corpo.append([f"{i}.", ""])
    t = Table(corpo, colWidths=[13.4 * cm, 4 * cm])
    t.setStyle(TableStyle([
        ("SPAN", (0, 0), (1, 0)), ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (1, 1), (1, -1), "RIGHT"),
        ("BOX", (0, 0), (-1, -1), 0.6, BLU), ("LINEBELOW", (0, 1), (-1, -1), 0.25, LINEA),
        ("BACKGROUND", (0, 0), (-1, 0), GRIGIO),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return [KeepTogether(t), Spacer(1, 0.35 * cm)]


def _pagina_note(r, ente, config) -> list:
    depositi = [(f"{c['cassa']} - {k['nome']}" if len(r["sit"]["casse"]) > 1 else k["nome"], k["saldo_finale"])
                for c in r["sit"]["casse"] for k in c["conti"] if k["tipo"] != "contanti"]
    st = [Paragraph("NOTE INTEGRATIVE SULLA SITUAZIONE ECONOMICA", S["titolo"]), Spacer(1, 0.35 * cm)]
    st += _dettaglio("DETTAGLIO DEPOSITI", "Conti correnti bancari e postali, libretti di deposito",
                     depositi, ("Conto", f"Saldo al 31-12-{r['anno']}"))
    st += _dettaglio("DETTAGLIO TITOLI", "Titoli, buoni postali o bancari, BTP, BOT, prodotti bancari o assicurativi "
                     "per TFR, fondi, ecc. (a valore nominale)",
                     [(x["descrizione"], x["importo"]) for x in ente["titoli"]], ("Titolo", f"Saldo al 31-12-{r['anno']}"))
    st += _dettaglio("DETTAGLIO CREDITI", "Debitore, motivo del credito, eventuale scadenza, importo",
                     [(x["descrizione"], x["importo"]) for x in ente["crediti"]])
    st += _dettaglio("DETTAGLIO DEBITI", "Prestiti e mutui presso banche o privati, debiti correnti per lavori o "
                     "forniture: creditore, motivo del debito, eventuale scadenza, importo",
                     [(x["descrizione"], x["importo"]) for x in ente["debiti"]])
    st.append(Paragraph("OSSERVAZIONI DEL REVISORE DEI CONTI", S["sez"]))
    for _ in range(5):
        st.append(Spacer(1, 0.55 * cm))
        st.append(HRFlowable(width="100%", thickness=0.4, color=LINEA))
    luogo = "Agrigento" if "AGRIGENTO" in _intestazione_diocesi(config) else "_" * 12
    st.append(Spacer(1, 0.6 * cm))
    st.append(Table([
        [Paragraph(f"{luogo}, {'_' * 10}", S["sx"]), Paragraph("BOLLO", S["firma"]),
         Paragraph("Il Revisore delegato", S["firma"])],
        ["", "", Paragraph("_" * 30, S["firma"])],
    ], colWidths=[5.8 * cm, 4 * cm, 7.4 * cm], rowHeights=[0.6 * cm, 1 * cm]))
    return st


def _cassa_effettiva(utente, cassa: Optional[str]) -> Optional[str]:
    cid = chiesa_utente(utente)
    return str(cid) if cid is not None else (cassa or None)


def _ambito(db: Session, cassa: Optional[str]) -> str:
    if cassa == "parrocchia":
        return "Cassa della parrocchia"
    if cassa and cassa.isdigit():
        return nome_cassa(int(cassa), nomi_chiese(db))
    return "Tutta la parrocchia (tutte le casse)"


def _numeri_pagina(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(GRAY)
    canvas.drawRightString(A4[0] - 1.8 * cm, 1 * cm, f"pag. {doc.page}")
    canvas.drawString(1.8 * cm, 1 * cm, getattr(doc, "piede", ""))
    canvas.restoreState()


@router.get("/rendiconto")
def pdf_rendiconto(
    anno: Optional[int] = Query(None),
    cassa: Optional[str] = Query(None, description="'parrocchia' o id della chiesa; vuoto = tutta la parrocchia"),
    inline: bool = Query(True),
    db: Session = Depends(get_db),
    utente: models.Utente = Depends(get_current_user),
):
    anno = anno or date.today().year
    cassa = _cassa_effettiva(utente, cassa)
    r = calcola_rendiconto(db, utente, anno, cassa)
    ente = _ente(db, cassa)
    config = _get_config(db)
    chiusura = db.get(models.ChiusuraAnno, anno)

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                            topMargin=1.5 * cm, bottomMargin=1.6 * cm, title=f"Rendiconto {anno} - {ente['nome']}")
    doc.piede = f"Rendiconto amministrativo {anno} - {ente['nome']}"
    st = _pagina_riepilogo(r, ente, config, chiusura, _ambito(db, cassa))
    st += [PageBreak()] + _pagina_entrate(r)
    st += [PageBreak()] + _pagina_uscite(r)
    st += [PageBreak()] + _pagina_note(r, ente, config)
    doc.build(st, onFirstPage=_numeri_pagina, onLaterPages=_numeri_pagina)
    buf.seek(0)
    suffisso = "parrocchia" if cassa == "parrocchia" else (f"chiesa{cassa}" if cassa else "completo")
    return _pdf_response(buf, f"rendiconto_{anno}_{suffisso}.pdf", inline)


# ── stampa mensile ────────────────────────────────────────────────────────────

def _tabella(righe, larghezze, importi_da=1, totale=True):
    t = Table(righe, colWidths=larghezze, repeatRows=1)
    stile = [
        ("FONTSIZE", (0, 0), (-1, -1), 8.5), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (importi_da, 0), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, LINEA),
        ("BACKGROUND", (0, 0), (-1, 0), BLU), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ]
    if totale:
        stile += [("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("BACKGROUND", (0, -1), (-1, -1), GRIGIO)]
    t.setStyle(TableStyle(stile))
    return t


@router.get("/contabilita-mese")
def pdf_mese(
    anno: int = Query(...),
    mese: int = Query(..., ge=1, le=12),
    cassa: Optional[str] = Query(None),
    inline: bool = Query(True),
    db: Session = Depends(get_db),
    utente: models.Utente = Depends(get_current_user),
):
    cassa = _cassa_effettiva(utente, cassa)
    conti = conti_visibili(db, utente, cassa)
    ids = {c.id for c in conti}
    if not ids:
        raise HTTPException(404, "Nessun conto da stampare")
    inizio, fine = periodo(anno, mese)
    sit = situazione(db, anno, conti, mese)
    config = _get_config(db)
    chiese = nomi_chiese(db)
    nome_mese = f"{MESI[mese - 1]} {anno}"
    cat = {c.id: c.nome for c in db.query(models.CategoriaContabile).all()}
    tutti = {c.id: c for c in db.query(models.ContoFinanziario).all()}
    piu_casse = len(sit["casse"]) > 1

    def nome_conto(i):
        c = tutti.get(i)
        if not c:
            return "?"
        return f"{nome_cassa(c.chiesa_id, chiese)} - {c.nome}" if piu_casse or c.id not in ids else c.nome

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.6 * cm, rightMargin=1.6 * cm,
                            topMargin=1.5 * cm, bottomMargin=1.6 * cm, title=f"Contabilità {nome_mese}")
    doc.piede = f"{config.nome} - contabilità di {nome_mese}"
    st = [
        Paragraph(_esc(config.nome or "Parrocchia"), S["diocesi"]),
        Paragraph(f"CONTABILITÀ DI {nome_mese.upper()}", S["titolo"]),
        Paragraph(f"{_esc(_ambito(db, cassa))} - dal {inizio:%d/%m/%Y} al {(date.fromordinal(fine.toordinal() - 1)):%d/%m/%Y}",
                  _st("Amb", fontSize=9, alignment=TA_CENTER, textColor=GRAY)),
        Spacer(1, 0.3 * cm),
        Paragraph("Situazione dei conti", S["sez"]),
    ]
    righe = [["Conto", f"Saldo 1/{mese}", "Entrate", "Uscite", "Giroconti", "Saldo fine mese"]]
    for c in sit["casse"]:
        for k in c["conti"]:
            righe.append([Paragraph(_esc(f"{c['cassa']} - {k['nome']}" if piu_casse else k["nome"]), S["cella"]),
                          eur(k["riporto"] + k["apertura"]), eur(k["entrate"]), eur(k["uscite"]),
                          eur(k["giro_in"] - k["giro_out"]), eur(k["saldo_finale"])])
    t = sit["totali"]
    righe.append(["Totale", eur(t["riporto"] + t["apertura"]), eur(t["entrate"]), eur(t["uscite"]),
                  eur(t["giro_in"] - t["giro_out"]), eur(t["saldo_finale"])])
    st.append(_tabella(righe, [5.6 * cm, 2.5 * cm, 2.3 * cm, 2.3 * cm, 2.3 * cm, 2.8 * cm]))

    movimenti = (db.query(M).filter(M.conto_id.in_(ids), M.data >= inizio, M.data < fine)
                 .order_by(M.data, M.id).all())
    st.append(Paragraph(f"Movimenti ({len(movimenti)})", S["sez"]))
    if movimenti:
        righe = [["Data", "Descrizione", "Categoria", "Conto", "Entrata", "Uscita"]]
        for m in movimenti:
            righe.append([f"{m.data:%d/%m}", Paragraph(_esc(m.descrizione or ""), S["cella"]),
                          Paragraph(_esc(cat.get(m.categoria_id, "")), S["piccolo"]),
                          Paragraph(_esc(nome_conto(m.conto_id)), S["piccolo"]),
                          eur(m.importo) if m.tipo == "entrata" else "",
                          eur(m.importo) if m.tipo == "uscita" else ""])
        righe.append(["", "Totale", "", "", eur(t["entrate"]), eur(t["uscite"])])
        st.append(_tabella(righe, [1.3 * cm, 6.4 * cm, 3 * cm, 3.1 * cm, 2 * cm, 2 * cm], importi_da=4))
    else:
        st.append(Paragraph("Nessun movimento nel mese.", S["piccolo"]))

    giroconti = [g for g in db.query(G).filter(G.data >= inizio, G.data < fine).order_by(G.data, G.id).all()
                 if g.conto_da_id in ids or g.conto_a_id in ids]
    if giroconti:
        st.append(Paragraph(f"Giroconti ({len(giroconti)})", S["sez"]))
        righe = [["Data", "Da", "A", "Importo"]] + [
            [f"{g.data:%d/%m}", Paragraph(_esc(nome_conto(g.conto_da_id)), S["cella"]),
             Paragraph(_esc(nome_conto(g.conto_a_id)), S["cella"]), eur(g.importo)] for g in giroconti]
        st.append(_tabella(righe, [1.3 * cm, 7 * cm, 7 * cm, 2.5 * cm], importi_da=3, totale=False))

    st.append(Spacer(1, 1 * cm))
    st.append(Table([
        [Paragraph(f"{_esc(config.citta or '')}, {date.today():%d/%m/%Y}", S["sx"]),
         Paragraph("L'Economo", S["firma"]), Paragraph("Il Parroco", S["firma"])],
        ["", Paragraph("_" * 24, S["firma"]), Paragraph("_" * 24, S["firma"])],
    ], colWidths=["34%", "33%", "33%"], rowHeights=[0.6 * cm, 1 * cm]))
    doc.build(st, onFirstPage=_numeri_pagina, onLaterPages=_numeri_pagina)
    buf.seek(0)
    suffisso = "parrocchia" if cassa == "parrocchia" else (f"chiesa{cassa}" if cassa else "completo")
    return _pdf_response(buf, f"contabilita_{anno}_{mese:02d}_{suffisso}.pdf", inline)
