import json
import os
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, List, Optional
from pydantic import AfterValidator, BaseModel, BeforeValidator


def _empty_to_none(v):
    """I form HTML inviano "" per una data lasciata vuota: trattala come assente."""
    return None if isinstance(v, str) and not v.strip() else v


# Data facoltativa che accetta anche la stringa vuota
OptDate = Annotated[Optional[date], BeforeValidator(_empty_to_none)]


def ora_locale(v):
    """Orario con fuso (es. "…T23:30:00Z" dal browser) → ora italiana senza fuso,
    come viene salvato nel database. Senza fuso resta com'è."""
    if isinstance(v, datetime) and v.tzinfo is not None:
        from zoneinfo import ZoneInfo
        return v.astimezone(ZoneInfo(os.getenv("TZ") or "Europe/Rome")).replace(tzinfo=None)
    return v


OraLocale = Annotated[datetime, AfterValidator(ora_locale)]


class VoceFuoriCassa(BaseModel):
    """Credito, debito o titolo del rendiconto diocesano."""
    descrizione: str = ""
    importo: Decimal = Decimal("0")


def _da_json(v):
    if isinstance(v, str):
        try:
            v = json.loads(v) if v.strip() else []
        except ValueError:
            return []
    return v


ListaFuoriCassa = Annotated[Optional[List[VoceFuoriCassa]], BeforeValidator(_da_json)]


class DatiDiocesani(BaseModel):
    codice_fiscale: Optional[str] = None
    cpae_data: OptDate = None
    cpae_verbale: Optional[str] = None
    crediti: ListaFuoriCassa = None
    debiti: ListaFuoriCassa = None
    titoli: ListaFuoriCassa = None


# ─── Auth ─────────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UtenteResponse"

class UtenteBase(BaseModel):
    nome: str
    cognome: str
    email: str
    ruolo: str = "lettura"
    chiesa_id: Optional[int] = None

class UtenteCreate(UtenteBase):
    password: str

class UtenteUpdate(BaseModel):
    nome: Optional[str] = None
    cognome: Optional[str] = None
    email: Optional[str] = None
    ruolo: Optional[str] = None
    attivo: Optional[bool] = None
    chiesa_id: Optional[int] = None

class CambiaPasswordRequest(BaseModel):
    password_attuale: str
    nuova_password: str

class ResetPasswordResponse(BaseModel):
    password_temporanea: str

class UtenteResponse(UtenteBase):
    id: int
    attivo: bool
    deve_cambiare_password: bool = False
    ultimo_accesso: Optional[datetime] = None
    created_at: Optional[datetime] = None
    model_config = {"from_attributes": True}

# update forward ref
TokenResponse.model_rebuild()


# ─── ParrocchiaConfig ─────────────────────────────────────────────────────────

class ParrocchiaConfigUpdate(DatiDiocesani):
    nome: Optional[str] = None
    diocesi: Optional[str] = None
    indirizzo: Optional[str] = None
    cap: Optional[str] = None
    citta: Optional[str] = None
    provincia: Optional[str] = None
    telefono: Optional[str] = None
    email: Optional[str] = None
    parroco: Optional[str] = None


class ParrocchiaConfigResponse(DatiDiocesani):
    id: int
    nome: str
    diocesi: Optional[str] = None
    indirizzo: Optional[str] = None
    cap: Optional[str] = None
    citta: Optional[str] = None
    provincia: Optional[str] = None
    telefono: Optional[str] = None
    email: Optional[str] = None
    parroco: Optional[str] = None
    logo_path: Optional[str] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ─── Battesimo ────────────────────────────────────────────────────────────────

class BattesimoBase(BaseModel):
    nome: str
    cognome: str
    data_nascita: OptDate = None
    luogo_nascita: Optional[str] = None
    data_battesimo: date
    luogo_battesimo: str
    chiesa_id: Optional[int] = None
    padre_nome: Optional[str] = None
    madre_nome: Optional[str] = None
    padrino_nome: Optional[str] = None
    madrina_nome: Optional[str] = None
    ministro: str
    numero_registro: Optional[str] = None
    anno_registro: Optional[int] = None
    note: Optional[str] = None


class BattesimoCreate(BattesimoBase):
    pass


class BattesimoUpdate(BaseModel):
    nome: Optional[str] = None
    cognome: Optional[str] = None
    data_nascita: OptDate = None
    luogo_nascita: Optional[str] = None
    data_battesimo: OptDate = None
    luogo_battesimo: Optional[str] = None
    chiesa_id: Optional[int] = None
    padre_nome: Optional[str] = None
    madre_nome: Optional[str] = None
    padrino_nome: Optional[str] = None
    madrina_nome: Optional[str] = None
    ministro: Optional[str] = None
    numero_registro: Optional[str] = None
    anno_registro: Optional[int] = None
    note: Optional[str] = None


class BattesimoResponse(BattesimoBase):
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ─── Cresima ──────────────────────────────────────────────────────────────────

class CresimaBase(BaseModel):
    nome: str
    cognome: str
    data_nascita: OptDate = None
    luogo_nascita: Optional[str] = None
    data_cresima: date
    luogo_cresima: str
    chiesa_id: Optional[int] = None
    padre_nome: Optional[str] = None
    madre_nome: Optional[str] = None
    padrino_nome: Optional[str] = None
    madrina_nome: Optional[str] = None
    ministro: str
    vescovo: Optional[str] = None
    numero_registro: Optional[str] = None
    anno_registro: Optional[int] = None
    note: Optional[str] = None


class CresimaCreate(CresimaBase):
    pass


class CresimaUpdate(BaseModel):
    nome: Optional[str] = None
    cognome: Optional[str] = None
    data_nascita: OptDate = None
    luogo_nascita: Optional[str] = None
    data_cresima: OptDate = None
    luogo_cresima: Optional[str] = None
    chiesa_id: Optional[int] = None
    padre_nome: Optional[str] = None
    madre_nome: Optional[str] = None
    padrino_nome: Optional[str] = None
    madrina_nome: Optional[str] = None
    ministro: Optional[str] = None
    vescovo: Optional[str] = None
    numero_registro: Optional[str] = None
    anno_registro: Optional[int] = None
    note: Optional[str] = None


class CresimaResponse(CresimaBase):
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ─── Comunione ────────────────────────────────────────────────────────────────

class ComunioneBase(BaseModel):
    nome: str
    cognome: str
    data_nascita: OptDate = None
    luogo_nascita: Optional[str] = None
    data_comunione: date
    luogo_comunione: Optional[str] = None
    chiesa_id: Optional[int] = None
    padre_nome: Optional[str] = None
    madre_nome: Optional[str] = None
    ministro: Optional[str] = None
    numero_registro: Optional[str] = None
    anno_registro: Optional[int] = None
    note: Optional[str] = None


class ComunioneCreate(ComunioneBase):
    pass


class ComunioneUpdate(BaseModel):
    nome: Optional[str] = None
    cognome: Optional[str] = None
    data_nascita: OptDate = None
    luogo_nascita: Optional[str] = None
    data_comunione: OptDate = None
    luogo_comunione: Optional[str] = None
    chiesa_id: Optional[int] = None
    padre_nome: Optional[str] = None
    madre_nome: Optional[str] = None
    ministro: Optional[str] = None
    numero_registro: Optional[str] = None
    anno_registro: Optional[int] = None
    note: Optional[str] = None


class ComunioneResponse(ComunioneBase):
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ─── Matrimonio ───────────────────────────────────────────────────────────────

class MatrimonioBase(BaseModel):
    sposo_nome: str
    sposo_cognome: str
    sposo_luogo_nascita: Optional[str] = None
    sposo_data_nascita: OptDate = None
    sposa_nome: str
    sposa_cognome: str
    sposa_luogo_nascita: Optional[str] = None
    sposa_data_nascita: OptDate = None
    data_matrimonio: date
    luogo_matrimonio: str
    chiesa_id: Optional[int] = None
    testimone1_nome: Optional[str] = None
    testimone2_nome: Optional[str] = None
    testimone3_nome: Optional[str] = None
    testimone4_nome: Optional[str] = None
    ministro: str
    numero_registro: Optional[str] = None
    anno_registro: Optional[int] = None
    note: Optional[str] = None


class MatrimonioCreate(MatrimonioBase):
    pass


class MatrimonioUpdate(BaseModel):
    sposo_nome: Optional[str] = None
    sposo_cognome: Optional[str] = None
    sposo_luogo_nascita: Optional[str] = None
    sposo_data_nascita: OptDate = None
    sposa_nome: Optional[str] = None
    sposa_cognome: Optional[str] = None
    sposa_luogo_nascita: Optional[str] = None
    sposa_data_nascita: OptDate = None
    data_matrimonio: OptDate = None
    luogo_matrimonio: Optional[str] = None
    chiesa_id: Optional[int] = None
    testimone1_nome: Optional[str] = None
    testimone2_nome: Optional[str] = None
    testimone3_nome: Optional[str] = None
    testimone4_nome: Optional[str] = None
    ministro: Optional[str] = None
    numero_registro: Optional[str] = None
    anno_registro: Optional[int] = None
    note: Optional[str] = None


class MatrimonioResponse(MatrimonioBase):
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ─── Rubrica ──────────────────────────────────────────────────────────────────

class FamigliaBase(BaseModel):
    cognome: str
    indirizzo: Optional[str] = None
    cap: Optional[str] = None
    citta: Optional[str] = None
    telefono: Optional[str] = None
    note: Optional[str] = None

class FamigliaCreate(FamigliaBase):
    pass

class FamigliaUpdate(BaseModel):
    cognome: Optional[str] = None
    indirizzo: Optional[str] = None
    cap: Optional[str] = None
    citta: Optional[str] = None
    telefono: Optional[str] = None
    note: Optional[str] = None

class FamigliaResponse(FamigliaBase):
    id: int
    num_persone: int = 0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = {"from_attributes": True}


class PersonaBase(BaseModel):
    nome: str
    cognome: str
    sesso: Optional[str] = None
    data_nascita: OptDate = None
    luogo_nascita: Optional[str] = None
    indirizzo: Optional[str] = None
    cap: Optional[str] = None
    citta: Optional[str] = None
    telefono: Optional[str] = None
    email: Optional[str] = None
    famiglia_id: Optional[int] = None
    note: Optional[str] = None

class PersonaCreate(PersonaBase):
    pass

class PersonaUpdate(BaseModel):
    nome: Optional[str] = None
    cognome: Optional[str] = None
    sesso: Optional[str] = None
    data_nascita: OptDate = None
    luogo_nascita: Optional[str] = None
    indirizzo: Optional[str] = None
    cap: Optional[str] = None
    citta: Optional[str] = None
    telefono: Optional[str] = None
    email: Optional[str] = None
    famiglia_id: Optional[int] = None
    note: Optional[str] = None

class PersonaSacramentoLink(BaseModel):
    tipo: str  # battesimo | cresima | matrimonio
    sacramento_id: int
    ruolo: Optional[str] = None  # sposo | sposa

class PersonaResponse(PersonaBase):
    id: int
    famiglia_cognome: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = {"from_attributes": True}

class PersonaDetail(PersonaResponse):
    battesimo: Optional["BattesimoResponse"] = None
    cresima: Optional["CresimaResponse"] = None
    matrimonio: Optional["MatrimonioResponse"] = None
    ruolo_matrimonio: Optional[str] = None


# ─── Contabilità ──────────────────────────────────────────────────────────────

from decimal import Decimal

class CategoriaContabileBase(BaseModel):
    nome: str
    tipo: str  # 'entrata' | 'uscita'
    colore: Optional[str] = None
    note: Optional[str] = None
    voce_rendiconto: Optional[str] = None

class CategoriaContabileCreate(CategoriaContabileBase):
    pass

class CategoriaContabileUpdate(BaseModel):
    nome: Optional[str] = None
    tipo: Optional[str] = None
    colore: Optional[str] = None
    note: Optional[str] = None
    voce_rendiconto: Optional[str] = None

class CategoriaContabileResponse(CategoriaContabileBase):
    id: int
    created_at: Optional[datetime] = None
    model_config = {"from_attributes": True}


class FornitoreBase(BaseModel):
    nome: str
    partita_iva: Optional[str] = None
    indirizzo: Optional[str] = None
    telefono: Optional[str] = None
    email: Optional[str] = None
    note: Optional[str] = None

class FornitoreCreate(FornitoreBase):
    pass

class FornitoreUpdate(BaseModel):
    nome: Optional[str] = None
    partita_iva: Optional[str] = None
    indirizzo: Optional[str] = None
    telefono: Optional[str] = None
    email: Optional[str] = None
    note: Optional[str] = None

class FornitoreResponse(FornitoreBase):
    id: int
    created_at: Optional[datetime] = None
    model_config = {"from_attributes": True}


class MovimentoContabileBase(BaseModel):
    data: date
    tipo: str  # 'entrata' | 'uscita'
    importo: Decimal
    descrizione: str
    categoria_id: Optional[int] = None
    fornitore_id: Optional[int] = None
    chiesa_id: Optional[int] = None
    conto_id: Optional[int] = None
    numero_documento: Optional[str] = None
    metodo_pagamento: Optional[str] = None
    note: Optional[str] = None

class MovimentoContabileCreate(MovimentoContabileBase):
    pass

class MovimentoContabileUpdate(BaseModel):
    data: OptDate = None
    tipo: Optional[str] = None
    importo: Optional[Decimal] = None
    descrizione: Optional[str] = None
    categoria_id: Optional[int] = None
    fornitore_id: Optional[int] = None
    chiesa_id: Optional[int] = None
    conto_id: Optional[int] = None
    numero_documento: Optional[str] = None
    metodo_pagamento: Optional[str] = None
    note: Optional[str] = None

class MovimentoContabileResponse(MovimentoContabileBase):
    id: int
    categoria_nome: Optional[str] = None
    fornitore_nome: Optional[str] = None
    chiesa_nome: Optional[str] = None
    conto_nome: Optional[str] = None
    anno_chiuso: bool = False
    allegato_path: Optional[str] = None
    allegato_nome: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = {"from_attributes": True}


class RiepilogoContabile(BaseModel):
    totale_entrate: Decimal
    totale_uscite: Decimal
    saldo: Decimal
    per_categoria: list[dict]  # [{categoria, tipo, totale}]


# ─── Scadenziario ─────────────────────────────────────────────────────────────

class CategoriaEventoBase(BaseModel):
    nome: str
    colore: str = "#6366f1"

class CategoriaEventoCreate(CategoriaEventoBase):
    pass

class CategoriaEventoUpdate(BaseModel):
    nome: Optional[str] = None
    colore: Optional[str] = None

class CategoriaEventoResponse(CategoriaEventoBase):
    id: int
    model_config = {"from_attributes": True}


class EventoBase(BaseModel):
    titolo: str
    descrizione: Optional[str] = None
    data_inizio: OraLocale
    data_fine: Optional[OraLocale] = None
    tutto_il_giorno: bool = False
    luogo: Optional[str] = None
    chiesa_id: Optional[int] = None
    categoria_id: Optional[int] = None
    ricorrenza: Optional[str] = None
    ricorrenza_fine: OptDate = None
    note: Optional[str] = None

class EventoCreate(EventoBase):
    pass

class EventoUpdate(BaseModel):
    titolo: Optional[str] = None
    descrizione: Optional[str] = None
    data_inizio: Optional[OraLocale] = None
    data_fine: Optional[OraLocale] = None
    tutto_il_giorno: Optional[bool] = None
    luogo: Optional[str] = None
    chiesa_id: Optional[int] = None
    categoria_id: Optional[int] = None
    ricorrenza: Optional[str] = None
    ricorrenza_fine: OptDate = None
    note: Optional[str] = None

class EventoResponse(EventoBase):
    id: int
    categoria_nome: Optional[str] = None
    chiesa_nome: Optional[str] = None
    categoria_colore: Optional[str] = None
    # For recurring occurrences, this is the computed occurrence date (not the original)
    occurrence_start: Optional[datetime] = None
    occurrence_end: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = {"from_attributes": True}


# ─── Moduli ───────────────────────────────────────────────────────────────────

class ModuloConfigResponse(BaseModel):
    id: int
    codice: str
    nome: str
    descrizione: Optional[str] = None
    icona: Optional[str] = None
    attivo: bool
    ordine: int
    model_config = {"from_attributes": True}

class ModuloConfigUpdate(BaseModel):
    attivo: bool


# ─── Sistema ──────────────────────────────────────────────────────────────────

class SistemaStats(BaseModel):
    versione: str
    db_size_mb: float
    totale_utenti: int
    totale_battesimi: int
    totale_cresime: int
    totale_matrimoni: int
    totale_persone: int
    totale_movimenti: int
    ultimo_backup: Optional[str] = None
    db_tipo: Optional[str] = None      # sqlite | postgresql
    db_host: Optional[str] = None      # host del database (mai credenziali)


class ApplicaLuogoRequest(BaseModel):
    valore: Optional[str] = None       # default: nome della parrocchia in Impostazioni
    sovrascrivi: bool = True           # False = compila solo i luoghi vuoti


class ApplicaLuogoResponse(BaseModel):
    valore: str
    battesimi: int
    comunioni: int
    cresime: int
    matrimoni: int


# ─── ReportTemplate (testo certificati) ───────────────────────────────────────

class ReportTemplateUpdate(BaseModel):
    titolo: Optional[str] = None
    intro: Optional[str] = None
    body: Optional[str] = None
    chiusura: Optional[str] = None
    firma_label: Optional[str] = None


class ReportTemplateResponse(BaseModel):
    tipo: str
    titolo: Optional[str] = None
    intro: Optional[str] = None
    body: Optional[str] = None
    chiusura: Optional[str] = None
    firma_label: Optional[str] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ─── Chiese (luoghi di culto della parrocchia) ────────────────────────────────

class ChiesaBase(DatiDiocesani):
    nome: str
    indirizzo: Optional[str] = None
    citta: Optional[str] = None
    cap: Optional[str] = None
    provincia: Optional[str] = None
    telefono: Optional[str] = None
    email: Optional[str] = None
    rettore: Optional[str] = None
    principale: bool = False
    attiva: bool = True
    ordine: int = 0
    note: Optional[str] = None


class ChiesaCreate(ChiesaBase):
    pass


class ChiesaUpdate(DatiDiocesani):
    nome: Optional[str] = None
    indirizzo: Optional[str] = None
    citta: Optional[str] = None
    cap: Optional[str] = None
    provincia: Optional[str] = None
    telefono: Optional[str] = None
    email: Optional[str] = None
    rettore: Optional[str] = None
    principale: Optional[bool] = None
    attiva: Optional[bool] = None
    ordine: Optional[int] = None
    note: Optional[str] = None


class ChiesaResponse(ChiesaBase):
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ChiesaConUtilizzo(ChiesaResponse):
    """Chiesa con il numero di registrazioni che la usano."""
    battesimi: int = 0
    comunioni: int = 0
    cresime: int = 0
    matrimoni: int = 0


class AssegnaChiesaRequest(BaseModel):
    # Se True riassegna anche i sacramenti già collegati a un'altra chiesa
    sovrascrivi: bool = False
    # Aggiorna anche il testo "luogo" con il nome della chiesa
    aggiorna_luogo: bool = True


# ─── Conti, giroconti, anni contabili ─────────────────────────────────────────

class ContoBase(BaseModel):
    nome: str
    tipo: str = "banca"  # contanti | banca | postale | altro
    chiesa_id: Optional[int] = None
    iban: Optional[str] = None
    saldo_iniziale: Decimal = Decimal("0")
    data_saldo_iniziale: OptDate = None
    attivo: bool = True
    ordine: int = 0
    note: Optional[str] = None


class ContoCreate(ContoBase):
    pass


class ContoUpdate(BaseModel):
    nome: Optional[str] = None
    tipo: Optional[str] = None
    iban: Optional[str] = None
    saldo_iniziale: Optional[Decimal] = None
    data_saldo_iniziale: OptDate = None
    attivo: Optional[bool] = None
    ordine: Optional[int] = None
    note: Optional[str] = None


class ContoResponse(ContoBase):
    id: int
    cassa: str = ""          # nome della cassa (parrocchia o chiesa)
    saldo_attuale: Decimal = Decimal("0")
    movimenti: int = 0       # movimenti + giroconti collegati
    model_config = {"from_attributes": True}


class GirocontoBase(BaseModel):
    data: date
    importo: Decimal
    conto_da_id: int
    conto_a_id: int
    descrizione: Optional[str] = None
    note: Optional[str] = None


class GirocontoCreate(GirocontoBase):
    pass


class GirocontoUpdate(BaseModel):
    data: OptDate = None
    importo: Optional[Decimal] = None
    conto_da_id: Optional[int] = None
    conto_a_id: Optional[int] = None
    descrizione: Optional[str] = None
    note: Optional[str] = None


class GirocontoResponse(GirocontoBase):
    id: int
    conto_da_nome: Optional[str] = None
    conto_a_nome: Optional[str] = None
    anno_chiuso: bool = False
    created_at: Optional[datetime] = None
    model_config = {"from_attributes": True}
