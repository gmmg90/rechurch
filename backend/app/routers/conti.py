"""Conti (contanti e banche), giroconti e anni contabili.

- Ogni cassa (la parrocchia, ``chiesa_id`` vuoto, o una chiesa) ha i suoi conti:
  un "Contanti" creato in automatico più le banche aggiunte dall'utente, ognuna
  con un saldo iniziale a una data.
- L'anno contabile è solare. Il riporto di un conto all'1/1 è calcolato:
  saldo iniziale + entrate − uscite ± giroconti fino al 31/12 precedente.
- Chiudendo un anno, movimenti e giroconti di quell'anno non si possono più
  modificare e il riporto diventa definitivo; solo l'amministratore riapre.
- I giroconti spostano denaro tra due conti senza essere entrate o uscite.
"""
import json
from datetime import date, datetime
from decimal import Decimal
from typing import Iterable, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import extract, func, or_
from sqlalchemy.orm import Session

from app import models, schemas
from app.auth import get_current_user, require_roles
from app.database import get_db
from app.permessi import chiesa_utente

router = APIRouter(prefix="/contabilita", tags=["contabilita"])

CASSA_PARROCCHIA = "Cassa parrocchia"
TIPI_CONTO = ("contanti", "banca", "postale", "altro")
M, G, C = models.MovimentoContabile, models.Giroconto, models.ContoFinanziario
ZERO = Decimal("0")


# ── utilità condivise ─────────────────────────────────────────────────────────

def nomi_chiese(db: Session) -> dict:
    return {c.id: c.nome for c in db.query(models.Chiesa).all()}


def nome_cassa(chiesa_id: Optional[int], chiese: dict) -> str:
    return chiese.get(chiesa_id, "Chiesa eliminata") if chiesa_id else CASSA_PARROCCHIA


def assicura_contanti(db: Session, chiesa_id: Optional[int]) -> models.ContoFinanziario:
    """Il conto "Contanti" della cassa (creato se manca). Non fa commit."""
    q = db.query(C).filter(C.tipo == "contanti")
    q = q.filter(C.chiesa_id == chiesa_id) if chiesa_id else q.filter(C.chiesa_id.is_(None))
    conto = q.order_by(C.attivo.desc(), C.id).first()
    if conto is None:
        conto = C(nome="Contanti", tipo="contanti", chiesa_id=chiesa_id, saldo_iniziale=ZERO, ordine=0)
        db.add(conto)
        db.flush()
    return conto


def inizializza_conti(db: Session) -> None:
    """All'avvio: un "Contanti" per ogni cassa e un conto per i movimenti che
    non ne hanno (quelli registrati prima dell'introduzione dei conti)."""
    casse = [None] + [c.id for c in db.query(models.Chiesa).all()]
    for cid in casse:
        assicura_contanti(db, cid)
    for m in db.query(M).filter(M.conto_id.is_(None)).all():
        m.conto_id = assicura_contanti(db, m.chiesa_id).id
    db.commit()


def anni_chiusi(db: Session) -> set:
    return {a for (a,) in db.query(models.ChiusuraAnno.anno).all()}


def verifica_anni_aperti(db: Session, *date_: Optional[date]) -> None:
    chiusi = anni_chiusi(db)
    for d in date_:
        if d is not None and d.year in chiusi:
            raise HTTPException(
                status_code=409,
                detail=f"L'anno {d.year} è chiuso: non si possono modificare i suoi movimenti. "
                       f"Un amministratore può riaprirlo dalla contabilità.",
            )


def conti_visibili(db: Session, utente, cassa: Optional[str] = None) -> list:
    """Conti che l'utente può vedere, eventualmente di una sola cassa."""
    q = db.query(C)
    cid = chiesa_utente(utente)
    if cid is not None:
        q = q.filter(C.chiesa_id == cid)
    elif cassa == "parrocchia":
        q = q.filter(C.chiesa_id.is_(None))
    elif cassa and str(cassa).isdigit():
        q = q.filter(C.chiesa_id == int(cassa))
    return q.order_by(C.chiesa_id.is_(None).desc(), C.chiesa_id, C.ordine, C.tipo != "contanti", C.nome).all()


def get_conto(db: Session, conto_id: int) -> models.ContoFinanziario:
    conto = db.get(C, conto_id)
    if conto is None:
        raise HTTPException(status_code=400, detail="Conto non trovato")
    return conto


def assegna_conto(db: Session, obj, utente) -> None:
    """Completa conto e cassa di un movimento. Il conto determina la cassa;
    senza conto si usa il "Contanti" della cassa del movimento."""
    cid = chiesa_utente(utente)
    if obj.conto_id:
        conto = get_conto(db, obj.conto_id)
        if cid is not None and conto.chiesa_id != cid:
            raise HTTPException(status_code=403, detail="Puoi usare solo i conti della tua chiesa")
        obj.chiesa_id = conto.chiesa_id
    else:
        obj.conto_id = assicura_contanti(db, obj.chiesa_id).id


# ── saldi e situazione per anno ───────────────────────────────────────────────

def _somma(q) -> Decimal:
    return Decimal(str(q.scalar() or 0))


def _flussi(db: Session, conto_id: int, dal: Optional[date], al: date) -> dict:
    """Entrate, uscite e giroconti del conto con data in [dal, al)."""
    def periodo(q, col):
        q = q.filter(col < al)
        return q.filter(col >= dal) if dal else q
    base_m = db.query(func.sum(M.importo)).filter(M.conto_id == conto_id)
    return {
        "entrate": _somma(periodo(base_m.filter(M.tipo == "entrata"), M.data)),
        "uscite": _somma(periodo(base_m.filter(M.tipo == "uscita"), M.data)),
        "giro_in": _somma(periodo(db.query(func.sum(G.importo)).filter(G.conto_a_id == conto_id), G.data)),
        "giro_out": _somma(periodo(db.query(func.sum(G.importo)).filter(G.conto_da_id == conto_id), G.data)),
    }


def _netto(f: dict) -> Decimal:
    return f["entrate"] - f["uscite"] + f["giro_in"] - f["giro_out"]


def periodo(anno: int, mese: Optional[int] = None) -> tuple:
    """Primo giorno del periodo e primo giorno dopo il periodo (anno o mese)."""
    if not mese:
        return date(anno, 1, 1), date(anno + 1, 1, 1)
    if not 1 <= mese <= 12:
        raise HTTPException(400, "Mese non valido")
    return date(anno, mese, 1), (date(anno + 1, 1, 1) if mese == 12 else date(anno, mese + 1, 1))


def situazione_conto(db: Session, conto, anno: int, mese: Optional[int] = None) -> dict:
    """Riporto all'inizio del periodo, flussi del periodo e saldo alla fine."""
    inizio, fine = periodo(anno, mese)
    apre = conto.data_saldo_iniziale
    iniziale = Decimal(str(conto.saldo_iniziale or 0))
    if apre is not None and apre >= fine:  # conto aperto dopo il periodo
        vuoto = {"entrate": ZERO, "uscite": ZERO, "giro_in": ZERO, "giro_out": ZERO}
        return {"riporto": ZERO, "apertura": ZERO, **vuoto, "saldo_finale": ZERO}
    if apre is None or apre <= inizio:
        riporto = iniziale + _netto(_flussi(db, conto.id, apre, inizio))
        apertura = ZERO
        anno_f = _flussi(db, conto.id, inizio, fine)
    else:  # aperto durante il periodo: il saldo iniziale è un'"apertura"
        riporto = ZERO
        apertura = iniziale
        anno_f = _flussi(db, conto.id, apre, fine)
    return {"riporto": riporto, "apertura": apertura, **anno_f,
            "saldo_finale": riporto + apertura + _netto(anno_f)}


def saldo_attuale(db: Session, conto) -> Decimal:
    domani = date.fromordinal(date.today().toordinal() + 1)
    return Decimal(str(conto.saldo_iniziale or 0)) + _netto(_flussi(db, conto.id, conto.data_saldo_iniziale, domani))


def situazione(db: Session, anno: int, conti: Iterable, mese: Optional[int] = None) -> dict:
    chiese = nomi_chiese(db)
    voci = ("riporto", "apertura", "entrate", "uscite", "giro_in", "giro_out", "saldo_finale")
    per_cassa: dict = {}
    totali = {k: ZERO for k in voci}
    for c in conti:
        s = situazione_conto(db, c, anno, mese)
        if not c.attivo and all(v == 0 for v in s.values()):
            continue  # conto chiuso e senza movimenti nell'anno
        cassa = per_cassa.setdefault(c.chiesa_id, {
            "chiesa_id": c.chiesa_id, "cassa": nome_cassa(c.chiesa_id, chiese),
            "conti": [], **{k: ZERO for k in voci},
        })
        cassa["conti"].append({"conto_id": c.id, "nome": c.nome, "tipo": c.tipo, "attivo": c.attivo, **s})
        for k in voci:
            cassa[k] += s[k]
            totali[k] += s[k]
    return {"casse": list(per_cassa.values()), "totali": totali}


def anni_con_dati(db: Session) -> set:
    anni = {date.today().year}
    for col in (M.data, G.data):
        anni |= {int(a) for (a,) in db.query(extract("year", col)).distinct().all() if a}
    anni |= {d.year for (d,) in db.query(C.data_saldo_iniziale).filter(C.data_saldo_iniziale.isnot(None)).all()}
    return anni


# ── conti ─────────────────────────────────────────────────────────────────────

def _conto_response(db: Session, c, chiese: dict) -> schemas.ContoResponse:
    r = schemas.ContoResponse.model_validate(c)
    r.cassa = nome_cassa(c.chiesa_id, chiese)
    r.saldo_attuale = saldo_attuale(db, c)
    r.movimenti = (db.query(M).filter(M.conto_id == c.id).count()
                   + db.query(G).filter(or_(G.conto_da_id == c.id, G.conto_a_id == c.id)).count())
    return r


@router.get("/conti/", response_model=List[schemas.ContoResponse])
def list_conti(cassa: Optional[str] = None, db: Session = Depends(get_db),
               utente: models.Utente = Depends(get_current_user)):
    chiese = nomi_chiese(db)
    return [_conto_response(db, c, chiese) for c in conti_visibili(db, utente, cassa)]


@router.get("/conti/destinazioni")
def destinazioni(db: Session = Depends(get_db), utente: models.Utente = Depends(get_current_user)):
    """Tutti i conti attivi (solo nome e cassa): servono come destinazione dei
    giroconti, es. una chiesa che versa sul conto della parrocchia."""
    chiese = nomi_chiese(db)
    return [{"id": c.id, "nome": c.nome, "tipo": c.tipo, "chiesa_id": c.chiesa_id,
             "cassa": nome_cassa(c.chiesa_id, chiese)}
            for c in db.query(C).filter(C.attivo == True).order_by(C.chiesa_id, C.ordine, C.nome).all()]  # noqa: E712


def _valida_conto(data, db: Session) -> None:
    if getattr(data, "tipo", None) is not None and data.tipo not in TIPI_CONTO:
        raise HTTPException(400, "Tipo di conto non valido")
    if getattr(data, "nome", None) is not None and not data.nome.strip():
        raise HTTPException(400, "Il nome è obbligatorio")
    if getattr(data, "chiesa_id", None) and db.get(models.Chiesa, data.chiesa_id) is None:
        raise HTTPException(400, "Chiesa non trovata")


@router.post("/conti/", response_model=schemas.ContoResponse, status_code=201)
def create_conto(data: schemas.ContoCreate, db: Session = Depends(get_db),
                 utente: models.Utente = Depends(require_roles("admin", "economo"))):
    _valida_conto(data, db)
    cid = chiesa_utente(utente)
    if cid is not None and data.chiesa_id != cid:
        raise HTTPException(403, "Puoi creare conti solo per la tua chiesa")
    verifica_anni_aperti(db, data.data_saldo_iniziale)
    obj = C(**data.model_dump())
    obj.nome = obj.nome.strip()
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return _conto_response(db, obj, nomi_chiese(db))


@router.put("/conti/{conto_id}", response_model=schemas.ContoResponse)
def update_conto(conto_id: int, data: schemas.ContoUpdate, db: Session = Depends(get_db),
                 utente: models.Utente = Depends(require_roles("admin", "economo"))):
    obj = db.get(C, conto_id)
    cid = chiesa_utente(utente)
    if obj is None or (cid is not None and obj.chiesa_id != cid):
        raise HTTPException(404, "Conto non trovato")
    _valida_conto(data, db)
    valori = data.model_dump(exclude_unset=True)
    if "saldo_iniziale" in valori or "data_saldo_iniziale" in valori:
        # Cambiare il saldo iniziale cambia i riporti degli anni successivi
        verifica_anni_aperti(db, obj.data_saldo_iniziale or date(1900, 1, 1),
                             valori.get("data_saldo_iniziale", obj.data_saldo_iniziale))
        if obj.data_saldo_iniziale is None and anni_chiusi(db):
            raise HTTPException(409, "Ci sono anni chiusi: il saldo iniziale di questo conto non si può più cambiare")
    for k, v in valori.items():
        setattr(obj, k, v.strip() if isinstance(v, str) and k == "nome" else v)
    db.commit()
    db.refresh(obj)
    return _conto_response(db, obj, nomi_chiese(db))


@router.delete("/conti/{conto_id}", status_code=204)
def delete_conto(conto_id: int, db: Session = Depends(get_db),
                 utente: models.Utente = Depends(require_roles("admin", "economo"))):
    obj = db.get(C, conto_id)
    cid = chiesa_utente(utente)
    if obj is None or (cid is not None and obj.chiesa_id != cid):
        raise HTTPException(404, "Conto non trovato")
    usato = (db.query(M).filter(M.conto_id == conto_id).count()
             + db.query(G).filter(or_(G.conto_da_id == conto_id, G.conto_a_id == conto_id)).count())
    if usato:
        raise HTTPException(409, "Il conto ha dei movimenti: disattivalo invece di eliminarlo")
    db.delete(obj)
    db.commit()


# ── giroconti ─────────────────────────────────────────────────────────────────

def _giroconto_response(db: Session, g, chiusi: set, chiese: dict) -> schemas.GirocontoResponse:
    r = schemas.GirocontoResponse.model_validate(g)
    for lato in ("da", "a"):
        conto = db.get(C, getattr(g, f"conto_{lato}_id"))
        if conto:
            setattr(r, f"conto_{lato}_nome", f"{nome_cassa(conto.chiesa_id, chiese)} – {conto.nome}")
    r.anno_chiuso = g.data.year in chiusi
    return r


def _valida_giroconto(db: Session, g, utente) -> None:
    if g.importo is None or Decimal(str(g.importo)) <= 0:
        raise HTTPException(400, "L'importo deve essere maggiore di zero")
    if g.conto_da_id == g.conto_a_id:
        raise HTTPException(400, "Scegli due conti diversi")
    da, a = get_conto(db, g.conto_da_id), get_conto(db, g.conto_a_id)
    cid = chiesa_utente(utente)
    if cid is not None and da.chiesa_id != cid:
        raise HTTPException(403, "Puoi spostare denaro solo dai conti della tua chiesa")
    if not a.attivo:
        raise HTTPException(400, "Il conto di destinazione non è attivo")


def _giroconto_visibile(g, utente, db: Session) -> bool:
    cid = chiesa_utente(utente)
    if cid is None:
        return True
    propri = {c.id for c in db.query(C).filter(C.chiesa_id == cid).all()}
    return g.conto_da_id in propri or g.conto_a_id in propri


@router.get("/giroconti/", response_model=List[schemas.GirocontoResponse])
def list_giroconti(anno: Optional[int] = None, conto_id: Optional[int] = None, cassa: Optional[str] = None,
                   db: Session = Depends(get_db), utente: models.Utente = Depends(get_current_user)):
    q = db.query(G)
    if anno:
        q = q.filter(G.data >= date(anno, 1, 1), G.data < date(anno + 1, 1, 1))
    ids = [c.id for c in conti_visibili(db, utente, cassa)]
    if conto_id:
        ids = [i for i in ids if i == conto_id]
    q = q.filter(or_(G.conto_da_id.in_(ids), G.conto_a_id.in_(ids)))
    chiusi, chiese = anni_chiusi(db), nomi_chiese(db)
    return [_giroconto_response(db, g, chiusi, chiese) for g in q.order_by(G.data.desc(), G.id.desc()).all()]


@router.post("/giroconti/", response_model=schemas.GirocontoResponse, status_code=201)
def create_giroconto(data: schemas.GirocontoCreate, db: Session = Depends(get_db),
                     utente: models.Utente = Depends(get_current_user)):
    g = G(**data.model_dump())
    _valida_giroconto(db, g, utente)
    verifica_anni_aperti(db, g.data)
    db.add(g)
    db.commit()
    db.refresh(g)
    return _giroconto_response(db, g, anni_chiusi(db), nomi_chiese(db))


@router.put("/giroconti/{gid}", response_model=schemas.GirocontoResponse)
def update_giroconto(gid: int, data: schemas.GirocontoUpdate, db: Session = Depends(get_db),
                     utente: models.Utente = Depends(get_current_user)):
    g = db.get(G, gid)
    if g is None or not _giroconto_visibile(g, utente, db):
        raise HTTPException(404, "Giroconto non trovato")
    data_prima = g.data
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(g, k, v)
    _valida_giroconto(db, g, utente)
    verifica_anni_aperti(db, data_prima, g.data)
    db.commit()
    db.refresh(g)
    return _giroconto_response(db, g, anni_chiusi(db), nomi_chiese(db))


@router.delete("/giroconti/{gid}", status_code=204)
def delete_giroconto(gid: int, db: Session = Depends(get_db), utente: models.Utente = Depends(get_current_user)):
    g = db.get(G, gid)
    if g is None or not _giroconto_visibile(g, utente, db):
        raise HTTPException(404, "Giroconto non trovato")
    cid = chiesa_utente(utente)
    if cid is not None and get_conto(db, g.conto_da_id).chiesa_id != cid:
        raise HTTPException(403, "Puoi eliminare solo i giroconti partiti dalla tua chiesa")
    verifica_anni_aperti(db, g.data)
    db.delete(g)
    db.commit()


# ── anni contabili ────────────────────────────────────────────────────────────

@router.get("/anni/")
def list_anni(db: Session = Depends(get_db), _: models.Utente = Depends(get_current_user)):
    chiusure = {c.anno: c for c in db.query(models.ChiusuraAnno).all()}
    return {
        "corrente": date.today().year,
        "anni": [
            {"anno": a, "chiuso": a in chiusure,
             "chiuso_il": chiusure[a].chiuso_il if a in chiusure else None,
             "chiuso_da": chiusure[a].chiuso_da if a in chiusure else None}
            for a in sorted(anni_con_dati(db) | set(chiusure), reverse=True)
        ],
    }


@router.get("/situazione/")
def get_situazione(anno: Optional[int] = None, cassa: Optional[str] = None, mese: Optional[int] = None,
                   db: Session = Depends(get_db), utente: models.Utente = Depends(get_current_user)):
    anno = anno or date.today().year
    chiusura = db.get(models.ChiusuraAnno, anno)
    return {"anno": anno, "mese": mese or None, "chiuso": chiusura is not None,
            "chiuso_il": chiusura.chiuso_il if chiusura else None,
            "chiuso_da": chiusura.chiuso_da if chiusura else None,
            **situazione(db, anno, conti_visibili(db, utente, cassa), mese or None)}


@router.get("/mesi/")
def get_mesi(anno: Optional[int] = None, cassa: Optional[str] = None, db: Session = Depends(get_db),
             utente: models.Utente = Depends(get_current_user)):
    """I 12 mesi dell'anno: riporto al 1° del mese, entrate, uscite,
    giroconti e saldo a fine mese (somma dei conti visibili)."""
    anno = anno or date.today().year
    conti = conti_visibili(db, utente, cassa)
    voci = ("riporto", "apertura", "entrate", "uscite", "giro_in", "giro_out", "saldo_finale")
    mesi = []
    for mese in range(1, 13):
        tot = {k: ZERO for k in voci}
        for c in conti:
            s = situazione_conto(db, c, anno, mese)
            for k in voci:
                tot[k] += s[k]
        mesi.append({"mese": mese, **tot})
    return {"anno": anno, "mesi": mesi}


@router.post("/anni/{anno}/chiudi")
def chiudi_anno(anno: int, db: Session = Depends(get_db),
                utente: models.Utente = Depends(require_roles("admin", "economo"))):
    if chiesa_utente(utente) is not None:
        raise HTTPException(403, "La chiusura dell'anno riguarda tutta la parrocchia")
    if anno >= date.today().year:
        raise HTTPException(400, f"Il {anno} non è ancora finito: si può chiudere dal 1° gennaio {anno + 1}")
    if db.get(models.ChiusuraAnno, anno):
        raise HTTPException(409, f"Il {anno} è già chiuso")
    chiusi = anni_chiusi(db)
    aperti = sorted(a for a in anni_con_dati(db) if a < anno and a not in chiusi)
    if aperti:
        raise HTTPException(409, "Prima chiudi gli anni precedenti: " + ", ".join(map(str, aperti)))
    saldi = {c.id: str(situazione_conto(db, c, anno)["saldo_finale"]) for c in db.query(C).all()}
    db.add(models.ChiusuraAnno(anno=anno, chiuso_da=f"{utente.nome} {utente.cognome}".strip(),
                               saldi=json.dumps(saldi)))
    db.commit()
    return {"anno": anno, "chiuso": True}


@router.post("/anni/{anno}/riapri")
def riapri_anno(anno: int, db: Session = Depends(get_db),
                _: models.Utente = Depends(require_roles("admin"))):
    obj = db.get(models.ChiusuraAnno, anno)
    if obj is None:
        raise HTTPException(404, f"Il {anno} non è chiuso")
    if db.get(models.ChiusuraAnno, anno + 1):
        raise HTTPException(409, f"Prima riapri il {anno + 1}")
    db.delete(obj)
    db.commit()
    return {"anno": anno, "chiuso": False, "riaperto_il": datetime.now()}
