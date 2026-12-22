import calendar
import os
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app import models, schemas
from app.auth import get_current_user
from app.routers.chiese import applica_chiesa
from app.permessi import filtra_query, forza_chiesa, verifica_record

router = APIRouter(prefix="/scadenziario", tags=["scadenziario"])


def _hydrate(ev: models.Evento, db: Session, occ_start: datetime = None, occ_end: datetime = None) -> schemas.EventoResponse:
    r = schemas.EventoResponse.model_validate(ev)
    if ev.categoria_id:
        cat = db.query(models.CategoriaEvento).filter(models.CategoriaEvento.id == ev.categoria_id).first()
        if cat:
            r.categoria_nome = cat.nome
            r.categoria_colore = cat.colore
    if ev.chiesa_id:
        chiesa = db.get(models.Chiesa, ev.chiesa_id)
        r.chiesa_nome = chiesa.nome if chiesa else None
    if occ_start:
        r.occurrence_start = occ_start
        r.occurrence_end = occ_end
    return r


def _occorrenza(inizio: datetime, ricorrenza: str, n: int) -> Optional[datetime]:
    """n-esima ripetizione, sempre calcolata dalla data iniziale: un evento del 31
    resta al 31 (o all'ultimo giorno dei mesi più corti) e uno del 29 febbraio
    torna al 29 negli anni bisestili."""
    if ricorrenza == "giornaliera":
        return inizio + timedelta(days=n)
    if ricorrenza == "settimanale":
        return inizio + timedelta(weeks=n)
    if ricorrenza in ("mensile", "annuale"):
        mesi = n if ricorrenza == "mensile" else 12 * n
        anno, mese = divmod(inizio.month - 1 + mesi, 12)
        anno += inizio.year
        mese += 1
        giorno = min(inizio.day, calendar.monthrange(anno, mese)[1])
        return inizio.replace(year=anno, month=mese, day=giorno)
    return None


def _expand_recurring(ev: models.Evento, dal: date, al: date) -> list[tuple[datetime, Optional[datetime]]]:
    """Ripetizioni dell'evento che cadono tra dal e al (compresi)."""
    inizio = ev.data_inizio
    durata = (ev.data_fine - inizio) if ev.data_fine else None
    fine = min(ev.ricorrenza_fine or al, al)
    if ev.ricorrenza not in ("giornaliera", "settimanale", "mensile", "annuale"):
        return []
    # Salta direttamente vicino a "dal": niente limite di iterazioni da esaurire
    # per eventi ripetuti da anni.
    giorni = (dal - inizio.date()).days
    if giorni <= 0:
        n = 0
    elif ev.ricorrenza == "giornaliera":
        n = giorni
    elif ev.ricorrenza == "settimanale":
        n = giorni // 7
    else:
        mesi = (dal.year - inizio.year) * 12 + dal.month - inizio.month - 1
        n = max(0, mesi if ev.ricorrenza == "mensile" else mesi // 12)
    risultato = []
    for _ in range(1000):
        occ = _occorrenza(inizio, ev.ricorrenza, n)
        if occ is None or occ.date() > fine:
            break
        if occ.date() >= dal:
            risultato.append((occ, occ + durata if durata else None))
        n += 1
    return risultato


def converti_orari_utc(db: Session) -> int:
    """Le versioni precedenti salvavano gli orari degli eventi in UTC (ma li
    rileggevano come ora italiana, con 1-2 ore di differenza). Li converte una
    volta sola in ora italiana."""
    from zoneinfo import ZoneInfo
    fuso = ZoneInfo(os.getenv("TZ") or "Europe/Rome")

    def locale(d):
        return d.replace(tzinfo=timezone.utc).astimezone(fuso).replace(tzinfo=None) if d else d
    eventi = db.query(models.Evento).filter(models.Evento.ora_locale.is_(None)).all()
    for ev in eventi:
        if ev.data_inizio and ev.data_inizio.tzinfo is None:
            ev.data_inizio = locale(ev.data_inizio)
            ev.data_fine = locale(ev.data_fine)
        ev.ora_locale = True
    if eventi:
        db.commit()
        print(f"[scadenziario] Orari di {len(eventi)} eventi convertiti in ora italiana")
    return len(eventi)


# ─── Categorie ───────────────────────────────────────────────────────────────

@router.get("/categorie/", response_model=List[schemas.CategoriaEventoResponse])
def list_categorie(db: Session = Depends(get_db), _: models.Utente = Depends(get_current_user)):
    return db.query(models.CategoriaEvento).order_by(models.CategoriaEvento.nome).all()

@router.post("/categorie/", response_model=schemas.CategoriaEventoResponse, status_code=201)
def create_categoria(data: schemas.CategoriaEventoCreate, db: Session = Depends(get_db), _: models.Utente = Depends(get_current_user)):
    obj = models.CategoriaEvento(**data.model_dump())
    db.add(obj); db.commit(); db.refresh(obj)
    return obj

@router.put("/categorie/{id}", response_model=schemas.CategoriaEventoResponse)
def update_categoria(id: int, data: schemas.CategoriaEventoUpdate, db: Session = Depends(get_db), _: models.Utente = Depends(get_current_user)):
    obj = db.query(models.CategoriaEvento).filter(models.CategoriaEvento.id == id).first()
    if not obj: raise HTTPException(404, "Categoria non trovata")
    for k, v in data.model_dump(exclude_unset=True).items(): setattr(obj, k, v)
    db.commit(); db.refresh(obj)
    return obj

@router.delete("/categorie/{id}", status_code=204)
def delete_categoria(id: int, db: Session = Depends(get_db), _: models.Utente = Depends(get_current_user)):
    obj = db.query(models.CategoriaEvento).filter(models.CategoriaEvento.id == id).first()
    if not obj: raise HTTPException(404, "Categoria non trovata")
    db.delete(obj); db.commit()


# ─── Eventi ───────────────────────────────────────────────────────────────────

@router.get("/eventi/", response_model=List[schemas.EventoResponse])
def list_eventi(
    dal: Optional[date] = None,
    al: Optional[date] = None,
    categoria_id: Optional[int] = None,
    chiesa_id: Optional[int] = None,
    db: Session = Depends(get_db),
    utente: models.Utente = Depends(get_current_user),
):
    q = filtra_query(db.query(models.Evento), models.Evento, utente)
    if categoria_id:
        q = q.filter(models.Evento.categoria_id == categoria_id)
    if chiesa_id:
        q = q.filter(models.Evento.chiesa_id == chiesa_id)
    eventi = q.all()

    _dal = dal or date.today().replace(day=1)
    # Senza "al": fino alla fine del mese di "dal" (anche a dicembre)
    _al = al or _dal.replace(day=calendar.monthrange(_dal.year, _dal.month)[1])

    result = []
    for ev in eventi:
        if ev.ricorrenza:
            for occ_start, occ_end in _expand_recurring(ev, _dal, _al):
                result.append(_hydrate(ev, db, occ_start, occ_end))
        else:
            ev_date = ev.data_inizio.date()
            ev_end_date = ev.data_fine.date() if ev.data_fine else ev_date
            if ev_date <= _al and ev_end_date >= _dal:
                result.append(_hydrate(ev, db))

    result.sort(key=lambda e: e.occurrence_start or e.data_inizio)
    return result


@router.post("/eventi/", response_model=schemas.EventoResponse, status_code=201)
def create_evento(data: schemas.EventoCreate, db: Session = Depends(get_db), utente: models.Utente = Depends(get_current_user)):
    obj = models.Evento(**data.model_dump(), ora_locale=True)
    forza_chiesa(obj, utente)
    applica_chiesa(db, obj, "luogo")
    db.add(obj); db.commit(); db.refresh(obj)
    return _hydrate(obj, db)


@router.get("/eventi/{id}", response_model=schemas.EventoResponse)
def get_evento(id: int, db: Session = Depends(get_db), utente: models.Utente = Depends(get_current_user)):
    ev = db.query(models.Evento).filter(models.Evento.id == id).first()
    if not ev: raise HTTPException(404, "Evento non trovato")
    verifica_record(ev, utente, "Evento non trovato")
    return _hydrate(ev, db)


@router.put("/eventi/{id}", response_model=schemas.EventoResponse)
def update_evento(id: int, data: schemas.EventoUpdate, db: Session = Depends(get_db), utente: models.Utente = Depends(get_current_user)):
    ev = db.query(models.Evento).filter(models.Evento.id == id).first()
    if not ev: raise HTTPException(404, "Evento non trovato")
    verifica_record(ev, utente, "Evento non trovato")
    for k, v in data.model_dump(exclude_unset=True).items(): setattr(ev, k, v)
    ev.ora_locale = True
    forza_chiesa(ev, utente)
    applica_chiesa(db, ev, "luogo")
    db.commit(); db.refresh(ev)
    return _hydrate(ev, db)


@router.delete("/eventi/{id}", status_code=204)
def delete_evento(id: int, db: Session = Depends(get_db), utente: models.Utente = Depends(get_current_user)):
    ev = db.query(models.Evento).filter(models.Evento.id == id).first()
    if not ev: raise HTTPException(404, "Evento non trovato")
    verifica_record(ev, utente, "Evento non trovato")
    db.delete(ev); db.commit()


@router.get("/prossimi/", response_model=List[schemas.EventoResponse])
def prossimi_eventi(
    giorni: int = 30,
    db: Session = Depends(get_db),
    utente: models.Utente = Depends(get_current_user),
):
    """Return upcoming events for the next N days — used by dashboard."""
    oggi = date.today()
    fine = oggi + timedelta(days=giorni)
    q = filtra_query(db.query(models.Evento), models.Evento, utente)
    eventi = q.all()
    result = []
    for ev in eventi:
        if ev.ricorrenza:
            for occ_start, occ_end in _expand_recurring(ev, oggi, fine):
                result.append(_hydrate(ev, db, occ_start, occ_end))
        else:
            ev_date = ev.data_inizio.date()
            if oggi <= ev_date <= fine:
                result.append(_hydrate(ev, db))
    result.sort(key=lambda e: e.occurrence_start or e.data_inizio)
    return result[:20]
