"""Import di categorie contabili e fornitori da Excel (.xlsx) o CSV.

Flusso: il file si carica con ``anteprima=true`` e si vede riga per riga cosa
succederà (nuova, già presente, errore); poi lo stesso file si carica con
``anteprima=false`` per salvarlo. I doppioni (stesso nome, e per le categorie
stesso tipo) non vengono creati due volte, né con le righe già presenti né
all'interno del file stesso.

La prima riga del file contiene i nomi delle colonne; sono riconosciuti anche
nomi alternativi (es. "P.IVA" per partita_iva) e non conta maiuscole/accenti.
"""
import csv
import io
import re
import unicodedata
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app import models
from app.auth import require_roles
from app.database import get_db

router = APIRouter(prefix="/contabilita/import", tags=["contabilita"])

MAX_BYTES = 5 * 1024 * 1024
MAX_RIGHE = 5000
COLORE_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
COLORI_DEFAULT = {"entrata": "#16a34a", "uscita": "#dc2626"}

# Colonne accettate per ogni tipo: campo → nomi riconosciuti (già normalizzati)
COLONNE = {
    "categorie": {
        "nome": {"nome", "categoria", "descrizione", "voce"},
        "tipo": {"tipo", "tipologia", "entrata/uscita", "entrata uscita", "movimento"},
        "colore": {"colore", "color"},
        "note": {"note", "nota", "annotazioni"},
    },
    "fornitori": {
        "nome": {"nome", "fornitore", "ragione sociale", "ragionesociale", "denominazione", "ditta"},
        "partita_iva": {"partita iva", "partita_iva", "piva", "p.iva", "p. iva", "p iva", "codice fiscale",
                        "cf", "c.f.", "p.iva/cf", "partita iva/cf", "partita iva / cf"},
        "indirizzo": {"indirizzo", "via", "sede"},
        "telefono": {"telefono", "tel", "tel.", "cellulare", "cell", "cell."},
        "email": {"email", "e-mail", "mail", "posta elettronica", "pec"},
        "note": {"note", "nota", "annotazioni"},
    },
}

# Testo dei file modello
MODELLI = {
    "categorie": [
        ["nome", "tipo", "colore", "note"],
        ["Offerte domenicali", "entrata", "#16a34a", ""],
        ["Battesimi e matrimoni", "entrata", "", "Offerte per i sacramenti"],
        ["Utenze", "uscita", "#dc2626", "Luce, gas, acqua"],
        ["Manutenzione", "uscita", "", ""],
    ],
    "fornitori": [
        ["nome", "partita_iva", "indirizzo", "telefono", "email", "note"],
        ["Enel Energia", "06655971007", "", "", "", "Luce chiesa"],
        ["Ferramenta Rossi", "01234567890", "Via Roma 1, Gela", "0933 123456", "info@ferramentarossi.it", ""],
    ],
}


def _norm(testo) -> str:
    s = unicodedata.normalize("NFKD", str(testo or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s.strip().lower())


def _celle_testo(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)  # es. partite IVA lette da Excel come numeri
    return str(v).strip()


def _leggi_righe(nome_file: str, contenuto: bytes) -> list[list[str]]:
    nome = (nome_file or "").lower()
    if nome.endswith((".xlsx", ".xlsm")):
        import openpyxl
        try:
            wb = openpyxl.load_workbook(io.BytesIO(contenuto), read_only=True, data_only=True)
        except Exception:
            raise HTTPException(400, "Il file Excel non si riesce a leggere: salvalo di nuovo come .xlsx e riprova")
        ws = wb.worksheets[0]
        righe = [[_celle_testo(c) for c in r] for r in ws.iter_rows(values_only=True)]
        wb.close()
        return righe
    if nome.endswith((".csv", ".txt")):
        testo = None
        for codifica in ("utf-8-sig", "cp1252"):
            try:
                testo = contenuto.decode(codifica)
                break
            except UnicodeDecodeError:
                continue
        if testo is None:
            testo = contenuto.decode("latin-1")  # non fallisce mai
        try:
            dialetto = csv.Sniffer().sniff(testo[:4096], delimiters=";,\t|")
            return [[c.strip() for c in r] for r in csv.reader(io.StringIO(testo), dialetto)]
        except csv.Error:
            sep = ";" if testo.count(";") > testo.count(",") else ","
            return [[c.strip() for c in r] for r in csv.reader(io.StringIO(testo), delimiter=sep)]
    if nome.endswith(".xls"):
        raise HTTPException(400, "Il vecchio formato .xls non è supportato: in Excel usa \"Salva con nome\" → .xlsx")
    raise HTTPException(400, "Formato non supportato: carica un file .xlsx oppure .csv")


def _mappa_colonne(intestazione: list[str], tipo: str) -> dict[str, int]:
    mappa = {}
    norm = [_norm(h) for h in intestazione]
    for campo, nomi in COLONNE[tipo].items():
        for i, h in enumerate(norm):
            if h in nomi or h.replace(" ", "") in {n.replace(" ", "") for n in nomi}:
                mappa.setdefault(campo, i)
                break
    if "nome" not in mappa:
        attesi = ", ".join(COLONNE[tipo])
        raise HTTPException(400, f"Nella prima riga manca la colonna \"nome\". Colonne previste: {attesi}")
    if tipo == "categorie" and "tipo" not in mappa:
        raise HTTPException(400, "Nella prima riga manca la colonna \"tipo\" (entrata o uscita)")
    return mappa


def _tipo_categoria(valore: str) -> Optional[str]:
    v = _norm(valore)
    if v in ("entrata", "entrate", "e", "+", "ricavo", "ricavi", "in"):
        return "entrata"
    if v in ("uscita", "uscite", "u", "-", "spesa", "spese", "costo", "costi", "out"):
        return "uscita"
    return None


def _analizza(db: Session, tipo: str, righe: list[list[str]]) -> list[dict]:
    if not righe:
        raise HTTPException(400, "Il file è vuoto")
    mappa = _mappa_colonne(righe[0], tipo)
    dati = [r for r in righe[1:] if any(c for c in r)]
    if len(dati) > MAX_RIGHE:
        raise HTTPException(400, f"Troppe righe ({len(dati)}): il massimo è {MAX_RIGHE}")

    if tipo == "categorie":
        esistenti = {(_norm(c.nome), c.tipo) for c in db.query(models.CategoriaContabile).all()}
    else:
        esistenti = {_norm(f.nome) for f in db.query(models.Fornitore).all()}
    nel_file: set = set()
    esito = []

    for n, r in enumerate(dati, start=2):
        valori = {campo: (r[i] if i < len(r) else "").strip() for campo, i in mappa.items()}
        riga = {"riga": n, "valori": valori, "stato": "nuova", "messaggio": ""}
        if not valori.get("nome"):
            riga.update(stato="errore", messaggio="Nome mancante")
        elif len(valori["nome"]) > 200:
            riga.update(stato="errore", messaggio="Nome troppo lungo (max 200 caratteri)")
        elif tipo == "categorie":
            t = _tipo_categoria(valori.get("tipo", ""))
            if t is None:
                riga.update(stato="errore", messaggio="Tipo non valido: scrivi entrata o uscita")
            else:
                valori["tipo"] = t
                colore = valori.get("colore", "")
                if colore and not COLORE_RE.match(colore):
                    riga["messaggio"] = "Colore non valido: uso quello predefinito"
                    colore = ""
                valori["colore"] = colore or COLORI_DEFAULT[t]
                chiave = (_norm(valori["nome"]), t)
                if chiave in esistenti:
                    riga.update(stato="presente", messaggio="Esiste già: non verrà duplicata")
                elif chiave in nel_file:
                    riga.update(stato="presente", messaggio="Ripetuta nel file: verrà creata una volta sola")
                nel_file.add(chiave)
        else:
            email = valori.get("email", "")
            if email and not EMAIL_RE.match(email):
                riga["messaggio"] = "Email non valida: non verrà salvata"
                valori["email"] = ""
            chiave = _norm(valori["nome"])
            if chiave in esistenti:
                riga.update(stato="presente", messaggio="Esiste già: non verrà duplicato")
            elif chiave in nel_file:
                riga.update(stato="presente", messaggio="Ripetuto nel file: verrà creato una volta sola")
            nel_file.add(chiave)
        esito.append(riga)
    return esito


def _valida_tipo(tipo: str) -> None:
    if tipo not in COLONNE:
        raise HTTPException(404, "Si possono importare solo categorie e fornitori")


@router.get("/modello/{tipo}")
def scarica_modello(tipo: str, _: models.Utente = Depends(require_roles("admin", "economo", "segreteria"))):
    """File Excel di esempio con le colonne giuste, da compilare."""
    _valida_tipo(tipo)
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = tipo.capitalize()
    for riga in MODELLI[tipo]:
        ws.append(riga)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill(start_color="16140F", end_color="16140F", fill_type="solid")
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = max(14, max(len(str(c.value or "")) for c in col) + 3)
    # Partite IVA come testo, così Excel non toglie gli zeri iniziali
    if tipo == "fornitori":
        for c in ws["B"]:
            c.number_format = "@"
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="modello_{tipo}.xlsx"'},
    )


@router.post("/{tipo}")
async def importa(
    tipo: str,
    anteprima: bool = True,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: models.Utente = Depends(require_roles("admin", "economo", "segreteria")),
):
    _valida_tipo(tipo)
    contenuto = await file.read(MAX_BYTES + 1)
    if len(contenuto) > MAX_BYTES:
        raise HTTPException(400, "File troppo grande (massimo 5 MB)")
    righe = _analizza(db, tipo, _leggi_righe(file.filename or "", contenuto))

    conteggio = {s: sum(1 for r in righe if r["stato"] == s) for s in ("nuova", "presente", "errore")}
    if not anteprima:
        for r in righe:
            if r["stato"] != "nuova":
                continue
            v = r["valori"]
            if tipo == "categorie":
                db.add(models.CategoriaContabile(
                    nome=v["nome"], tipo=v["tipo"], colore=v.get("colore"), note=v.get("note") or None))
            else:
                db.add(models.Fornitore(
                    nome=v["nome"], partita_iva=v.get("partita_iva") or None, indirizzo=v.get("indirizzo") or None,
                    telefono=v.get("telefono") or None, email=v.get("email") or None, note=v.get("note") or None))
        db.commit()
    return {"tipo": tipo, "anteprima": anteprima, "conteggio": conteggio, "righe": righe}
