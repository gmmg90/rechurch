from datetime import datetime
from sqlalchemy import Boolean, Column, Integer, String, Date, DateTime, Text, ForeignKey, Numeric
from sqlalchemy.sql import func
from app.database import Base


class Utente(Base):
    __tablename__ = "utenti"
    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String(100), nullable=False)
    cognome = Column(String(100), nullable=False)
    email = Column(String(200), unique=True, nullable=False, index=True)
    password_hash = Column(String(500), nullable=False)
    ruolo = Column(String(50), nullable=False, default="lettura")  # admin/segreteria/economo/lettura
    # Se impostata (e il ruolo non è admin) l'utente vede solo i dati di questa chiesa
    chiesa_id = Column(Integer, ForeignKey("chiese.id", ondelete="SET NULL"), nullable=True)
    attivo = Column(Boolean, default=True, nullable=False)
    # Password provvisoria (creata o reimpostata dall'amministratore): va cambiata al primo accesso
    deve_cambiare_password = Column(Boolean, default=False, nullable=False)
    # Le sessioni aperte prima di questo momento non valgono piu'
    password_cambiata_il = Column(DateTime(timezone=True), nullable=True)
    ultimo_accesso = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ParrocchiaConfig(Base):
    __tablename__ = "parrocchia_config"

    id = Column(Integer, primary_key=True, default=1)
    nome = Column(String(200), nullable=False, default="Parrocchia")
    diocesi = Column(String(200), nullable=True)
    indirizzo = Column(String(300), nullable=True)
    cap = Column(String(10), nullable=True)
    citta = Column(String(100), nullable=True)
    provincia = Column(String(50), nullable=True)
    telefono = Column(String(50), nullable=True)
    email = Column(String(200), nullable=True)
    parroco = Column(String(200), nullable=True)
    logo_path = Column(String(500), nullable=True)
    # Dati del rendiconto diocesano (intestazione e "fuori cassa")
    codice_fiscale = Column(String(20), nullable=True)
    cpae_data = Column(Date, nullable=True)  # approvazione del Consiglio Affari Economici
    cpae_verbale = Column(String(30), nullable=True)
    crediti = Column(Text, nullable=True)  # JSON: [{"descrizione": "...", "importo": "12.50"}]
    debiti = Column(Text, nullable=True)
    titoli = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Chiesa(Base):
    """Chiesa / luogo di culto della parrocchia. Una parrocchia può averne più di
    una (chiesa parrocchiale, chiese sussidiarie, rettorie, cappelle...)."""
    __tablename__ = "chiese"
    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String(200), nullable=False)
    indirizzo = Column(String(300), nullable=True)
    cap = Column(String(10), nullable=True)
    citta = Column(String(100), nullable=True)
    provincia = Column(String(50), nullable=True)
    telefono = Column(String(50), nullable=True)
    email = Column(String(200), nullable=True)
    rettore = Column(String(200), nullable=True)  # firma dei certificati della chiesa
    principale = Column(Boolean, default=False, nullable=False)  # chiesa parrocchiale
    attiva = Column(Boolean, default=True, nullable=False)
    ordine = Column(Integer, default=0, nullable=False)
    note = Column(Text, nullable=True)
    # Dati del rendiconto diocesano (intestazione e "fuori cassa")
    codice_fiscale = Column(String(20), nullable=True)
    cpae_data = Column(Date, nullable=True)  # approvazione del Consiglio Affari Economici
    cpae_verbale = Column(String(30), nullable=True)
    crediti = Column(Text, nullable=True)  # JSON: [{"descrizione": "...", "importo": "12.50"}]
    debiti = Column(Text, nullable=True)
    titoli = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Battesimo(Base):
    __tablename__ = "battesimi"

    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String(100), nullable=False)
    cognome = Column(String(100), nullable=False)
    data_nascita = Column(Date, nullable=True)
    luogo_nascita = Column(String(200), nullable=True)
    data_battesimo = Column(Date, nullable=False)
    luogo_battesimo = Column(String(200), nullable=False)
    chiesa_id = Column(Integer, ForeignKey("chiese.id", ondelete="SET NULL"), nullable=True, index=True)
    padre_nome = Column(String(200), nullable=True)
    madre_nome = Column(String(200), nullable=True)
    padrino_nome = Column(String(200), nullable=True)
    madrina_nome = Column(String(200), nullable=True)
    ministro = Column(String(200), nullable=False)
    numero_registro = Column(String(50), nullable=True)
    anno_registro = Column(Integer, nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Cresima(Base):
    __tablename__ = "cresime"

    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String(100), nullable=False)
    cognome = Column(String(100), nullable=False)
    data_nascita = Column(Date, nullable=True)
    luogo_nascita = Column(String(200), nullable=True)
    data_cresima = Column(Date, nullable=False)
    luogo_cresima = Column(String(200), nullable=False)
    chiesa_id = Column(Integer, ForeignKey("chiese.id", ondelete="SET NULL"), nullable=True, index=True)
    padre_nome = Column(String(200), nullable=True)
    madre_nome = Column(String(200), nullable=True)
    padrino_nome = Column(String(200), nullable=True)
    madrina_nome = Column(String(200), nullable=True)
    ministro = Column(String(200), nullable=False)
    vescovo = Column(String(200), nullable=True)
    numero_registro = Column(String(50), nullable=True)
    anno_registro = Column(Integer, nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Comunione(Base):
    __tablename__ = "comunioni"

    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String(100), nullable=False)
    cognome = Column(String(100), nullable=False)
    data_nascita = Column(Date, nullable=True)
    luogo_nascita = Column(String(200), nullable=True)
    data_comunione = Column(Date, nullable=False)
    luogo_comunione = Column(String(200), nullable=True)
    chiesa_id = Column(Integer, ForeignKey("chiese.id", ondelete="SET NULL"), nullable=True, index=True)
    padre_nome = Column(String(200), nullable=True)
    madre_nome = Column(String(200), nullable=True)
    ministro = Column(String(200), nullable=True)
    numero_registro = Column(String(50), nullable=True)
    anno_registro = Column(Integer, nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Matrimonio(Base):
    __tablename__ = "matrimoni"

    id = Column(Integer, primary_key=True, index=True)
    sposo_nome = Column(String(100), nullable=False)
    sposo_cognome = Column(String(100), nullable=False)
    sposo_luogo_nascita = Column(String(200), nullable=True)
    sposo_data_nascita = Column(Date, nullable=True)
    sposa_nome = Column(String(100), nullable=False)
    sposa_cognome = Column(String(100), nullable=False)
    sposa_luogo_nascita = Column(String(200), nullable=True)
    sposa_data_nascita = Column(Date, nullable=True)
    data_matrimonio = Column(Date, nullable=False)
    luogo_matrimonio = Column(String(200), nullable=False)
    chiesa_id = Column(Integer, ForeignKey("chiese.id", ondelete="SET NULL"), nullable=True, index=True)
    testimone1_nome = Column(String(200), nullable=True)
    testimone2_nome = Column(String(200), nullable=True)
    testimone3_nome = Column(String(200), nullable=True)
    testimone4_nome = Column(String(200), nullable=True)
    ministro = Column(String(200), nullable=False)
    numero_registro = Column(String(50), nullable=True)
    anno_registro = Column(Integer, nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Famiglia(Base):
    __tablename__ = "famiglie"
    id = Column(Integer, primary_key=True, index=True)
    cognome = Column(String(100), nullable=False)
    indirizzo = Column(String(300), nullable=True)
    cap = Column(String(10), nullable=True)
    citta = Column(String(100), nullable=True)
    telefono = Column(String(50), nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Persona(Base):
    __tablename__ = "persone"
    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String(100), nullable=False)
    cognome = Column(String(100), nullable=False)
    sesso = Column(String(1), nullable=True)  # M/F
    data_nascita = Column(Date, nullable=True)
    luogo_nascita = Column(String(200), nullable=True)
    indirizzo = Column(String(300), nullable=True)
    cap = Column(String(10), nullable=True)
    citta = Column(String(100), nullable=True)
    telefono = Column(String(50), nullable=True)
    email = Column(String(200), nullable=True)
    famiglia_id = Column(Integer, ForeignKey("famiglie.id", ondelete="SET NULL"), nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class PersonaSacramento(Base):
    __tablename__ = "persona_sacramenti"
    id = Column(Integer, primary_key=True, index=True)
    persona_id = Column(Integer, ForeignKey("persone.id", ondelete="CASCADE"), nullable=False)
    tipo = Column(String(20), nullable=False)  # battesimo | cresima | matrimonio
    sacramento_id = Column(Integer, nullable=False)
    ruolo = Column(String(20), nullable=True)  # sposo | sposa (only for matrimonio)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class CategoriaContabile(Base):
    __tablename__ = "categorie_contabili"
    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String(100), nullable=False)
    tipo = Column(String(10), nullable=False)  # 'entrata' | 'uscita'
    colore = Column(String(7), nullable=True)  # hex color e.g. '#3b82f6'
    note = Column(Text, nullable=True)
    voce_rendiconto = Column(String(10), nullable=True)  # codice in app/rendiconto_voci.py
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Fornitore(Base):
    __tablename__ = "fornitori"
    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String(200), nullable=False)
    partita_iva = Column(String(20), nullable=True)
    indirizzo = Column(String(300), nullable=True)
    telefono = Column(String(50), nullable=True)
    email = Column(String(200), nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class MovimentoContabile(Base):
    __tablename__ = "movimenti_contabili"
    id = Column(Integer, primary_key=True, index=True)
    data = Column(Date, nullable=False)
    tipo = Column(String(10), nullable=False)  # 'entrata' | 'uscita'
    importo = Column(Numeric(12, 2), nullable=False)
    descrizione = Column(String(500), nullable=False)
    categoria_id = Column(Integer, ForeignKey("categorie_contabili.id"), nullable=True)
    fornitore_id = Column(Integer, ForeignKey("fornitori.id"), nullable=True)
    chiesa_id = Column(Integer, ForeignKey("chiese.id", ondelete="SET NULL"), nullable=True, index=True)
    # Conto (contanti o banca) da cui entra/esce il denaro; la cassa (chiesa_id)
    # è quella del conto
    conto_id = Column(Integer, ForeignKey("conti.id"), nullable=True, index=True)
    numero_documento = Column(String(50), nullable=True)
    metodo_pagamento = Column(String(50), nullable=True)  # contanti | bonifico | carta | assegno
    note = Column(Text, nullable=True)
    allegato_path = Column(String(500), nullable=True)
    allegato_nome = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class CategoriaEvento(Base):
    __tablename__ = "categorie_eventi"
    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String(100), nullable=False)
    colore = Column(String(7), nullable=False, default="#6366f1")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Evento(Base):
    __tablename__ = "eventi"
    id = Column(Integer, primary_key=True, index=True)
    titolo = Column(String(200), nullable=False)
    descrizione = Column(Text, nullable=True)
    data_inizio = Column(DateTime(timezone=True), nullable=False)
    data_fine = Column(DateTime(timezone=True), nullable=True)
    tutto_il_giorno = Column(Boolean, default=False, nullable=False)
    luogo = Column(String(300), nullable=True)
    chiesa_id = Column(Integer, ForeignKey("chiese.id", ondelete="SET NULL"), nullable=True, index=True)
    categoria_id = Column(Integer, ForeignKey("categorie_eventi.id"), nullable=True)
    ricorrenza = Column(String(20), nullable=True)  # None | 'giornaliera' | 'settimanale' | 'mensile' | 'annuale'
    ricorrenza_fine = Column(Date, nullable=True)
    note = Column(Text, nullable=True)
    # True = orari salvati in ora italiana. Vuoto = evento creato prima della
    # correzione, salvato in UTC: all'avvio viene convertito una volta sola.
    ora_locale = Column(Boolean, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ModuloConfig(Base):
    __tablename__ = "moduli_config"
    id = Column(Integer, primary_key=True, index=True)
    codice = Column(String(50), unique=True, nullable=False, index=True)
    nome = Column(String(100), nullable=False)
    descrizione = Column(Text, nullable=True)
    icona = Column(String(50), nullable=True)
    attivo = Column(Boolean, default=True, nullable=False)
    ordine = Column(Integer, default=0, nullable=False)


class ReportTemplate(Base):
    """Testo dei certificati. Una riga per tipo di sacramento.
    Ogni sezione è una stringa con segnaposti tipo {nome}, {cognome}, {data_battesimo}, etc.
    """
    __tablename__ = "report_templates"

    tipo = Column(String(20), primary_key=True)  # battesimi|comunioni|cresime|matrimoni
    titolo = Column(Text, nullable=True)
    intro = Column(Text, nullable=True)
    body = Column(Text, nullable=True)          # corpo, può contenere \n\n per separare paragrafi
    chiusura = Column(Text, nullable=True)
    firma_label = Column(String(100), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Segnalazione(Base):
    """Record da controllare segnalato a mano o dall'import dell'archivio
    (informazioni che i controlli automatici non possono ricavare dai dati)."""
    __tablename__ = "segnalazioni"
    id = Column(Integer, primary_key=True, index=True)
    tipo = Column(String(20), nullable=False)        # battesimi|comunioni|cresime|matrimoni|archivio
    record_id = Column(Integer, nullable=True)       # None se il record non esiste nell'app
    persona = Column(String(300), nullable=True)
    categoria = Column(String(50), nullable=False)
    messaggio = Column(Text, nullable=False)
    origine = Column(String(20), nullable=False, default="manuale")  # import | manuale
    risolta = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class VerificaIgnorata(Base):
    """Controllo automatico confermato come corretto dall'utente ("è corretto così")."""
    __tablename__ = "verifiche_ignorate"
    id = Column(Integer, primary_key=True, index=True)
    chiave = Column(String(120), unique=True, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ContoFinanziario(Base):
    """Conto di una cassa: il contante o un conto bancario/postale.
    Ogni cassa (la parrocchia, chiesa_id vuoto, o una chiesa) ha i suoi conti."""
    __tablename__ = "conti"
    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String(150), nullable=False)
    tipo = Column(String(20), nullable=False, default="banca")  # contanti | banca | postale | altro
    chiesa_id = Column(Integer, ForeignKey("chiese.id", ondelete="SET NULL"), nullable=True, index=True)
    iban = Column(String(40), nullable=True)
    # Saldo all'inizio del giorno data_saldo_iniziale (vuota = dall'inizio)
    saldo_iniziale = Column(Numeric(12, 2), nullable=False, default=0)
    data_saldo_iniziale = Column(Date, nullable=True)
    attivo = Column(Boolean, default=True, nullable=False)
    ordine = Column(Integer, default=0, nullable=False)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Giroconto(Base):
    """Spostamento di denaro tra due conti (versamento, prelievo, bonifico).
    Non è un'entrata né un'uscita: cambia solo i saldi dei due conti."""
    __tablename__ = "giroconti"
    id = Column(Integer, primary_key=True, index=True)
    data = Column(Date, nullable=False, index=True)
    importo = Column(Numeric(12, 2), nullable=False)
    conto_da_id = Column(Integer, ForeignKey("conti.id"), nullable=False, index=True)
    conto_a_id = Column(Integer, ForeignKey("conti.id"), nullable=False, index=True)
    descrizione = Column(String(500), nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ChiusuraAnno(Base):
    """Anno contabile chiuso: movimenti e giroconti di quell'anno non si possono
    più modificare e il riporto all'anno successivo è definitivo."""
    __tablename__ = "chiusure_anno"
    anno = Column(Integer, primary_key=True)
    chiuso_il = Column(DateTime(timezone=True), server_default=func.now())
    chiuso_da = Column(String(200), nullable=True)
    saldi = Column(Text, nullable=True)  # JSON {conto_id: saldo finale} al momento della chiusura
