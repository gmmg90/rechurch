import os
import shutil
from decimal import Decimal
from typing import List, Optional
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from fastapi.responses import StreamingResponse, FileResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
import io

from app.paths import get_uploads_dir

UPLOAD_DIR = str(get_uploads_dir() / "contabilita")
os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED_MIME = {
    "image/jpeg", "image/png", "image/gif", "image/webp",
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
MAX_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB

from app.database import get_db
from app import models, schemas
from app.auth import get_current_user
from app.routers.chiese import applica_chiesa
from app.permessi import chiesa_utente, forza_chiesa, verifica_record
from app.routers.conti import anni_chiusi, assegna_conto, verifica_anni_aperti
from app.rendiconto_voci import VOCI, VOCE, voce_valida
from app.auth import require_roles

router = APIRouter(prefix="/contabilita", tags=["contabilita"])

M = models.MovimentoContabile
CASSA_PARROCCHIA = "Cassa parrocchia"


def _filtra_cassa(q, utente, chiesa_id: Optional[int] = None, cassa: Optional[str] = None):
    """Ogni movimento è di una chiesa (chiesa_id) o della parrocchia (chiesa_id
    vuoto). ``cassa`` vale "parrocchia" oppure l'id di una chiesa; un utente
    limitato vede sempre e solo la cassa della sua chiesa."""
    cid = chiesa_utente(utente)
    if cid is not None:
        return q.filter(M.chiesa_id == cid)
    if cassa == "parrocchia":
        return q.filter(M.chiesa_id.is_(None))
    if cassa and cassa.isdigit():
        chiesa_id = int(cassa)
    if chiesa_id:
        q = q.filter(M.chiesa_id == chiesa_id)
    return q


def _nomi_chiese(db: Session) -> dict:
    return {c.id: c.nome for c in db.query(models.Chiesa).all()}


def _periodo(q, col, anno: Optional[int], dal: Optional[date], al: Optional[date]):
    """Filtro per anno contabile (solare) e/o intervallo di date."""
    if anno:
        q = q.filter(col >= date(anno, 1, 1), col < date(anno + 1, 1, 1))
    if dal:
        q = q.filter(col >= dal)
    if al:
        q = q.filter(col <= al)
    return q


def _hydrate(db: Session, m, chiese: Optional[dict] = None, chiusi: Optional[set] = None) -> schemas.MovimentoContabileResponse:
    d = schemas.MovimentoContabileResponse.model_validate(m)
    if m.conto_id:
        conto = db.get(models.ContoFinanziario, m.conto_id)
        d.conto_nome = conto.nome if conto else None
    d.anno_chiuso = bool(m.data and m.data.year in (chiusi if chiusi is not None else anni_chiusi(db)))
    if m.categoria_id:
        cat = db.query(models.CategoriaContabile).filter(models.CategoriaContabile.id == m.categoria_id).first()
        d.categoria_nome = cat.nome if cat else None
    if m.fornitore_id:
        forn = db.query(models.Fornitore).filter(models.Fornitore.id == m.fornitore_id).first()
        d.fornitore_nome = forn.nome if forn else None
    chiese = chiese if chiese is not None else _nomi_chiese(db)
    d.chiesa_nome = chiese.get(m.chiesa_id) if m.chiesa_id else CASSA_PARROCCHIA
    return d


# ─── Categorie ───────────────────────────────────────────────────────────────

@router.get("/categorie/", response_model=List[schemas.CategoriaContabileResponse])
def list_categorie(
    tipo: Optional[str] = None,
    db: Session = Depends(get_db),
    _: models.Utente = Depends(get_current_user),
):
    q = db.query(models.CategoriaContabile)
    if tipo:
        q = q.filter(models.CategoriaContabile.tipo == tipo)
    return q.order_by(models.CategoriaContabile.tipo, models.CategoriaContabile.nome).all()


@router.post("/categorie/", response_model=schemas.CategoriaContabileResponse, status_code=201)
def create_categoria(
    data: schemas.CategoriaContabileCreate,
    db: Session = Depends(get_db),
    _: models.Utente = Depends(get_current_user),
):
    data.nome = (data.nome or "").strip()
    if not data.nome:
        raise HTTPException(400, "Il nome è obbligatorio")
    if data.tipo not in ("entrata", "uscita"):
        raise HTTPException(400, "Il tipo deve essere entrata o uscita")
    if db.query(models.CategoriaContabile).filter(
        func.lower(models.CategoriaContabile.nome) == data.nome.lower(),
        models.CategoriaContabile.tipo == data.tipo,
    ).first():
        raise HTTPException(409, f"Esiste già la categoria di {data.tipo} \"{data.nome}\"")
    data.voce_rendiconto = data.voce_rendiconto or None
    if not voce_valida(data.voce_rendiconto, data.tipo):
        raise HTTPException(400, "Voce del rendiconto non valida per questo tipo")
    obj = models.CategoriaContabile(**data.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.put("/categorie/{id}", response_model=schemas.CategoriaContabileResponse)
def update_categoria(
    id: int,
    data: schemas.CategoriaContabileUpdate,
    db: Session = Depends(get_db),
    _: models.Utente = Depends(get_current_user),
):
    obj = db.query(models.CategoriaContabile).filter(models.CategoriaContabile.id == id).first()
    if not obj:
        raise HTTPException(404, "Categoria non trovata")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(obj, k, v or None if k == "voce_rendiconto" else v)
    if obj.voce_rendiconto and not voce_valida(obj.voce_rendiconto, obj.tipo):
        raise HTTPException(400, "Voce del rendiconto non valida per questo tipo")
    db.commit()
    db.refresh(obj)
    return obj


@router.get("/voci-rendiconto/")
def voci_rendiconto(_: models.Utente = Depends(get_current_user)):
    """Voci del rendiconto diocesano, per collegarle alle categorie."""
    return [VOCE[v[0]] for v in VOCI]


@router.post("/categorie/modello-diocesano")
def crea_categorie_diocesane(
    db: Session = Depends(get_db),
    _: models.Utente = Depends(require_roles("admin", "economo", "segreteria")),
):
    """Crea una categoria per ogni voce del rendiconto diocesano che non ha
    ancora una categoria collegata. Una categoria esistente con lo stesso nome
    viene collegata invece di essere duplicata."""
    C = models.CategoriaContabile
    collegate = {v for (v,) in db.query(C.voce_rendiconto).filter(C.voce_rendiconto.isnot(None)).all()}
    create, collegate_ora = 0, 0
    for codice, tipo, _n, _t, nome, _s in VOCI:
        if codice in collegate:
            continue
        esistente = db.query(C).filter(func.lower(C.nome) == nome.lower(), C.tipo == tipo).first()
        if esistente:
            if not esistente.voce_rendiconto:
                esistente.voce_rendiconto = codice
                collegate_ora += 1
            continue
        db.add(C(nome=nome, tipo=tipo, voce_rendiconto=codice,
                 colore="#16a34a" if tipo == "entrata" else "#dc2626"))
        create += 1
    db.commit()
    return {"create": create, "collegate": collegate_ora}


@router.delete("/categorie/{id}", status_code=204)
def delete_categoria(
    id: int,
    db: Session = Depends(get_db),
    _: models.Utente = Depends(get_current_user),
):
    obj = db.query(models.CategoriaContabile).filter(models.CategoriaContabile.id == id).first()
    if not obj:
        raise HTTPException(404, "Categoria non trovata")
    db.delete(obj)
    db.commit()


# ─── Fornitori ────────────────────────────────────────────────────────────────

@router.get("/fornitori/", response_model=List[schemas.FornitoreResponse])
def list_fornitori(
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    _: models.Utente = Depends(get_current_user),
):
    q = db.query(models.Fornitore)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(
            models.Fornitore.nome.ilike(like),
            models.Fornitore.partita_iva.ilike(like),
        ))
    return q.order_by(models.Fornitore.nome).all()


@router.post("/fornitori/", response_model=schemas.FornitoreResponse, status_code=201)
def create_fornitore(
    data: schemas.FornitoreCreate,
    db: Session = Depends(get_db),
    _: models.Utente = Depends(get_current_user),
):
    data.nome = (data.nome or "").strip()
    if not data.nome:
        raise HTTPException(400, "Il nome è obbligatorio")
    if db.query(models.Fornitore).filter(func.lower(models.Fornitore.nome) == data.nome.lower()).first():
        raise HTTPException(409, f"Esiste già il fornitore \"{data.nome}\"")
    obj = models.Fornitore(**data.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.put("/fornitori/{id}", response_model=schemas.FornitoreResponse)
def update_fornitore(
    id: int,
    data: schemas.FornitoreUpdate,
    db: Session = Depends(get_db),
    _: models.Utente = Depends(get_current_user),
):
    obj = db.query(models.Fornitore).filter(models.Fornitore.id == id).first()
    if not obj:
        raise HTTPException(404, "Fornitore non trovato")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/fornitori/{id}", status_code=204)
def delete_fornitore(
    id: int,
    db: Session = Depends(get_db),
    _: models.Utente = Depends(get_current_user),
):
    obj = db.query(models.Fornitore).filter(models.Fornitore.id == id).first()
    if not obj:
        raise HTTPException(404, "Fornitore non trovato")
    db.delete(obj)
    db.commit()


# ─── Movimenti ────────────────────────────────────────────────────────────────

@router.get("/movimenti/", response_model=List[schemas.MovimentoContabileResponse])
def list_movimenti(
    search: Optional[str] = None,
    tipo: Optional[str] = None,
    categoria_id: Optional[int] = None,
    fornitore_id: Optional[int] = None,
    chiesa_id: Optional[int] = None,
    cassa: Optional[str] = None,
    conto_id: Optional[int] = None,
    anno: Optional[int] = None,
    dal: Optional[date] = None,
    al: Optional[date] = None,
    skip: int = 0,
    limit: int = 1000,
    db: Session = Depends(get_db),
    utente: models.Utente = Depends(get_current_user),
):
    q = _filtra_cassa(db.query(models.MovimentoContabile), utente, chiesa_id, cassa)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(
            models.MovimentoContabile.descrizione.ilike(like),
            models.MovimentoContabile.numero_documento.ilike(like),
        ))
    if tipo:
        q = q.filter(models.MovimentoContabile.tipo == tipo)
    if categoria_id:
        q = q.filter(models.MovimentoContabile.categoria_id == categoria_id)
    if fornitore_id:
        q = q.filter(models.MovimentoContabile.fornitore_id == fornitore_id)
    if conto_id:
        q = q.filter(models.MovimentoContabile.conto_id == conto_id)
    q = _periodo(q, models.MovimentoContabile.data, anno, dal, al)

    movimenti = q.order_by(models.MovimentoContabile.data.desc(), models.MovimentoContabile.id.desc()).offset(skip).limit(limit).all()
    chiese, chiusi = _nomi_chiese(db), anni_chiusi(db)
    return [_hydrate(db, m, chiese, chiusi) for m in movimenti]


@router.post("/movimenti/", response_model=schemas.MovimentoContabileResponse, status_code=201)
def create_movimento(
    data: schemas.MovimentoContabileCreate,
    db: Session = Depends(get_db),
    utente: models.Utente = Depends(get_current_user),
):
    obj = models.MovimentoContabile(**data.model_dump())
    forza_chiesa(obj, utente)
    applica_chiesa(db, obj)
    assegna_conto(db, obj, utente)
    verifica_anni_aperti(db, obj.data)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return _hydrate(db, obj)


@router.get("/movimenti/{id}", response_model=schemas.MovimentoContabileResponse)
def get_movimento(
    id: int,
    db: Session = Depends(get_db),
    utente: models.Utente = Depends(get_current_user),
):
    m = db.query(models.MovimentoContabile).filter(models.MovimentoContabile.id == id).first()
    if not m:
        raise HTTPException(404, "Movimento non trovato")
    verifica_record(m, utente, "Movimento non trovato")
    return _hydrate(db, m)


@router.put("/movimenti/{id}", response_model=schemas.MovimentoContabileResponse)
def update_movimento(
    id: int,
    data: schemas.MovimentoContabileUpdate,
    db: Session = Depends(get_db),
    utente: models.Utente = Depends(get_current_user),
):
    obj = db.query(models.MovimentoContabile).filter(models.MovimentoContabile.id == id).first()
    if not obj:
        raise HTTPException(404, "Movimento non trovato")
    verifica_record(obj, utente, "Movimento non trovato")
    data_prima = obj.data
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    forza_chiesa(obj, utente)
    applica_chiesa(db, obj)
    assegna_conto(db, obj, utente)
    verifica_anni_aperti(db, data_prima, obj.data)
    db.commit()
    db.refresh(obj)
    return _hydrate(db, obj)


@router.delete("/movimenti/{id}", status_code=204)
def delete_movimento(
    id: int,
    db: Session = Depends(get_db),
    utente: models.Utente = Depends(get_current_user),
):
    obj = db.query(models.MovimentoContabile).filter(models.MovimentoContabile.id == id).first()
    if not obj:
        raise HTTPException(404, "Movimento non trovato")
    verifica_record(obj, utente, "Movimento non trovato")
    verifica_anni_aperti(db, obj.data)
    if obj.allegato_path and os.path.exists(obj.allegato_path):
        os.remove(obj.allegato_path)
    db.delete(obj)
    db.commit()


# ─── Allegati ─────────────────────────────────────────────────────────────────

@router.post("/movimenti/{id}/allegato", response_model=schemas.MovimentoContabileResponse)
async def upload_allegato(
    id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    utente: models.Utente = Depends(get_current_user),
):
    obj = db.query(models.MovimentoContabile).filter(models.MovimentoContabile.id == id).first()
    if not obj:
        raise HTTPException(404, "Movimento non trovato")
    verifica_record(obj, utente, "Movimento non trovato")

    if file.content_type not in ALLOWED_MIME:
        raise HTTPException(400, f"Tipo file non supportato: {file.content_type}")

    content = await file.read()
    if len(content) > MAX_SIZE_BYTES:
        raise HTTPException(400, "File troppo grande (max 10 MB)")

    # Remove old attachment if present
    if obj.allegato_path and os.path.exists(obj.allegato_path):
        os.remove(obj.allegato_path)

    # Sanitise filename and save
    safe_name = os.path.basename(file.filename or "allegato")
    dest = os.path.join(UPLOAD_DIR, f"{id}_{safe_name}")
    with open(dest, "wb") as f:
        f.write(content)

    obj.allegato_path = dest
    obj.allegato_nome = file.filename
    db.commit()
    db.refresh(obj)
    return _hydrate(db, obj)


@router.get("/movimenti/{id}/allegato")
def download_allegato(
    id: int,
    db: Session = Depends(get_db),
    utente: models.Utente = Depends(get_current_user),
):
    obj = db.query(models.MovimentoContabile).filter(models.MovimentoContabile.id == id).first()
    if not obj or not obj.allegato_path:
        raise HTTPException(404, "Allegato non trovato")
    verifica_record(obj, utente, "Allegato non trovato")
    if not os.path.exists(obj.allegato_path):
        raise HTTPException(404, "File non trovato sul disco")
    return FileResponse(
        obj.allegato_path,
        filename=obj.allegato_nome or os.path.basename(obj.allegato_path),
    )


@router.delete("/movimenti/{id}/allegato", status_code=204)
def delete_allegato(
    id: int,
    db: Session = Depends(get_db),
    utente: models.Utente = Depends(get_current_user),
):
    obj = db.query(models.MovimentoContabile).filter(models.MovimentoContabile.id == id).first()
    if not obj:
        raise HTTPException(404, "Movimento non trovato")
    verifica_record(obj, utente, "Movimento non trovato")
    if obj.allegato_path and os.path.exists(obj.allegato_path):
        os.remove(obj.allegato_path)
    obj.allegato_path = None
    obj.allegato_nome = None
    db.commit()


# ─── Riepilogo ────────────────────────────────────────────────────────────────

@router.get("/riepilogo/")
def riepilogo(
    dal: Optional[date] = None,
    al: Optional[date] = None,
    chiesa_id: Optional[int] = None,
    cassa: Optional[str] = None,
    anno: Optional[int] = None,
    db: Session = Depends(get_db),
    utente: models.Utente = Depends(get_current_user),
):
    q = _filtra_cassa(db.query(models.MovimentoContabile), utente, chiesa_id, cassa)
    q = _periodo(q, models.MovimentoContabile.data, anno, dal, al)

    movimenti = q.all()

    tot_entrate = sum(float(m.importo) for m in movimenti if m.tipo == 'entrata')
    tot_uscite = sum(float(m.importo) for m in movimenti if m.tipo == 'uscita')

    # Per categoria
    cat_totali: dict = {}
    for m in movimenti:
        key = m.categoria_id
        if key not in cat_totali:
            cat = db.query(models.CategoriaContabile).filter(models.CategoriaContabile.id == key).first() if key else None
            cat_totali[key] = {
                "categoria_id": key,
                "categoria": cat.nome if cat else "Senza categoria",
                "tipo": m.tipo,
                "colore": cat.colore if cat else "#9ca3af",
                "totale": 0.0,
            }
        cat_totali[key]["totale"] += float(m.importo)

    # Per cassa (chiese + parrocchia)
    nomi = _nomi_chiese(db)
    casse: dict = {}
    for m in movimenti:
        c = casse.setdefault(m.chiesa_id, {
            "chiesa_id": m.chiesa_id,
            "cassa": nomi.get(m.chiesa_id, "Chiesa eliminata") if m.chiesa_id else CASSA_PARROCCHIA,
            "entrate": 0.0, "uscite": 0.0,
        })
        c["entrate" if m.tipo == "entrata" else "uscite"] += float(m.importo)
    per_cassa = []
    for c in casse.values():
        c["entrate"], c["uscite"] = round(c["entrate"], 2), round(c["uscite"], 2)
        c["saldo"] = round(c["entrate"] - c["uscite"], 2)
        per_cassa.append(c)
    per_cassa.sort(key=lambda c: (c["chiesa_id"] is not None, c["cassa"]))

    return {
        "per_cassa": per_cassa,
        "totale_entrate": round(tot_entrate, 2),
        "totale_uscite": round(tot_uscite, 2),
        "saldo": round(tot_entrate - tot_uscite, 2),
        "per_categoria": sorted(cat_totali.values(), key=lambda x: -x["totale"]),
    }


# ─── Export Excel ─────────────────────────────────────────────────────────────

def _fogli_anno(wb, db: Session, utente, anno: int, cassa: Optional[str], header_fill, header_font) -> None:
    """Fogli aggiuntivi per l'anno contabile: situazione dei conti e giroconti."""
    from openpyxl.styles import Font
    from app.routers.conti import conti_visibili, situazione, nome_cassa, nomi_chiese

    conti = conti_visibili(db, utente, cassa)
    sit = situazione(db, anno, conti)
    ws = wb.create_sheet("Situazione conti")
    intest = ["Cassa", "Conto", "Riporto 1/1", "Apertura", "Entrate", "Uscite", "Giroconti in", "Giroconti out", "Saldo 31/12"]
    for col, h in enumerate(intest, 1):
        c = ws.cell(row=1, column=col, value=h)
        c.fill, c.font = header_fill, header_font
    r = 2
    for cassa_ in sit["casse"]:
        for k in cassa_["conti"]:
            valori = [cassa_["cassa"], k["nome"], k["riporto"], k["apertura"], k["entrate"], k["uscite"],
                      k["giro_in"], k["giro_out"], k["saldo_finale"]]
            for col, v in enumerate(valori, 1):
                cell = ws.cell(row=r, column=col, value=float(v) if col > 2 else v)
                if col > 2:
                    cell.number_format = '#,##0.00'
            r += 1
    t = sit["totali"]
    for col, v in enumerate(["TOTALE", "", t["riporto"], t["apertura"], t["entrate"], t["uscite"],
                             t["giro_in"], t["giro_out"], t["saldo_finale"]], 1):
        cell = ws.cell(row=r, column=col, value=float(v) if col > 2 else v)
        cell.font = Font(bold=True)
        if col > 2:
            cell.number_format = '#,##0.00'
    for col in "AB":
        ws.column_dimensions[col].width = 28
    for col in "CDEFGHI":
        ws.column_dimensions[col].width = 15

    ids = {c.id for c in conti}
    chiese = nomi_chiese(db)
    tutti = {c.id: c for c in db.query(models.ContoFinanziario).all()}
    nome = lambda i: f"{nome_cassa(tutti[i].chiesa_id, chiese)} – {tutti[i].nome}" if i in tutti else ""  # noqa: E731
    wg = wb.create_sheet("Giroconti")
    for col, h in enumerate(["Data", "Da", "A", "Importo (€)", "Descrizione"], 1):
        c = wg.cell(row=1, column=col, value=h)
        c.fill, c.font = header_fill, header_font
    giro = (db.query(models.Giroconto)
            .filter(models.Giroconto.data >= date(anno, 1, 1), models.Giroconto.data < date(anno + 1, 1, 1))
            .order_by(models.Giroconto.data).all())
    r = 2
    for g in giro:
        if g.conto_da_id not in ids and g.conto_a_id not in ids:
            continue
        for col, v in enumerate([g.data.isoformat(), nome(g.conto_da_id), nome(g.conto_a_id), float(g.importo), g.descrizione or ""], 1):
            cell = wg.cell(row=r, column=col, value=v)
            if col == 4:
                cell.number_format = '#,##0.00'
        r += 1
    for col, w in zip("ABCDE", (12, 36, 36, 14, 40)):
        wg.column_dimensions[col].width = w

@router.get("/export/excel")
def export_excel(
    dal: Optional[date] = None,
    al: Optional[date] = None,
    chiesa_id: Optional[int] = None,
    cassa: Optional[str] = None,
    anno: Optional[int] = None,
    db: Session = Depends(get_db),
    utente: models.Utente = Depends(get_current_user),
):
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    q = _filtra_cassa(db.query(models.MovimentoContabile), utente, chiesa_id, cassa)
    q = _periodo(q, models.MovimentoContabile.data, anno, dal, al)
    movimenti = q.order_by(models.MovimentoContabile.data.desc()).all()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Movimenti"

    # Header
    headers = ["Data", "Tipo", "Descrizione", "Importo (€)", "Categoria", "Fornitore", "N° Documento", "Metodo Pagamento", "Note", "Cassa", "Conto"]
    nomi_conti = {c.id: c.nome for c in db.query(models.ContoFinanziario).all()}
    nomi_chiese = _nomi_chiese(db)
    header_fill = PatternFill(start_color="1e3a5f", end_color="1e3a5f", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    # Rows
    for row_idx, m in enumerate(movimenti, 2):
        cat = db.query(models.CategoriaContabile).filter(models.CategoriaContabile.id == m.categoria_id).first() if m.categoria_id else None
        forn = db.query(models.Fornitore).filter(models.Fornitore.id == m.fornitore_id).first() if m.fornitore_id else None

        ws.cell(row=row_idx, column=1, value=m.data.isoformat() if m.data else "")
        ws.cell(row=row_idx, column=2, value="Entrata" if m.tipo == "entrata" else "Uscita")
        ws.cell(row=row_idx, column=3, value=m.descrizione)
        cell_importo = ws.cell(row=row_idx, column=4, value=float(m.importo))
        cell_importo.number_format = '#,##0.00'
        if m.tipo == "entrata":
            cell_importo.font = Font(color="166534")  # green
        else:
            cell_importo.font = Font(color="991b1b")  # red
        ws.cell(row=row_idx, column=5, value=cat.nome if cat else "")
        ws.cell(row=row_idx, column=6, value=forn.nome if forn else "")
        ws.cell(row=row_idx, column=7, value=m.numero_documento or "")
        ws.cell(row=row_idx, column=8, value=m.metodo_pagamento or "")
        ws.cell(row=row_idx, column=9, value=m.note or "")
        ws.cell(row=row_idx, column=10, value=nomi_chiese.get(m.chiesa_id, "") if m.chiesa_id else CASSA_PARROCCHIA)
        ws.cell(row=row_idx, column=11, value=nomi_conti.get(m.conto_id, ""))

    # Auto column widths
    for col in range(1, len(headers) + 1):
        max_len = max(
            (len(str(ws.cell(row=r, column=col).value or "")) for r in range(1, ws.max_row + 1)),
            default=10,
        )
        ws.column_dimensions[get_column_letter(col)].width = min(max_len + 4, 50)

    # Totals row
    tot_row = ws.max_row + 2
    ws.cell(row=tot_row, column=3, value="TOTALE ENTRATE:").font = Font(bold=True)
    ws.cell(row=tot_row, column=4, value=sum(float(m.importo) for m in movimenti if m.tipo == "entrata")).number_format = '#,##0.00'
    ws.cell(row=tot_row + 1, column=3, value="TOTALE USCITE:").font = Font(bold=True)
    ws.cell(row=tot_row + 1, column=4, value=sum(float(m.importo) for m in movimenti if m.tipo == "uscita")).number_format = '#,##0.00'
    ws.cell(row=tot_row + 2, column=3, value="SALDO:").font = Font(bold=True)
    saldo = sum(float(m.importo) for m in movimenti if m.tipo == "entrata") - sum(float(m.importo) for m in movimenti if m.tipo == "uscita")
    ws.cell(row=tot_row + 2, column=4, value=saldo).number_format = '#,##0.00'

    if anno:
        _fogli_anno(wb, db, utente, anno, cassa, header_fill, header_font)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    filename = f"contabilita_{anno}.xlsx" if anno else f"contabilita_{dal or 'inizio'}_{al or 'oggi'}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
