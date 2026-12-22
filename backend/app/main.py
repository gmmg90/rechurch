import os
import mimetypes

# Assicura i MIME corretti per gli asset PWA serviti da FileResponse
mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("text/javascript", ".js")

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from apscheduler.schedulers.background import BackgroundScheduler

from app.database import engine, Base, SessionLocal
from app import models
from app.auth import hash_password
from app.paths import get_uploads_dir, get_static_dir
from app.routers import battesimi, cresime, matrimoni, comunioni, import_data, stats
from app.routers import config as config_router
from app.routers import pdf as pdf_router
from app.routers import auth as auth_router
from app.routers import backup as backup_router
from app.routers import rubrica as rubrica_router
from app.routers import contabilita as contabilita_router
from app.routers import scadenziario as scadenziario_router
from app.routers import report_templates as report_templates_router
from app.routers import verifiche as verifiche_router
from app.routers import chiese as chiese_router
from app.routers import conti as conti_router
from app.routers import rendiconto as rendiconto_router
from app.routers import import_anagrafiche as import_anagrafiche_router
from app.migrations import aggiungi_colonne_mancanti

app = FastAPI(
    title="ReChurch API",
    description="Gestione parrocchiale completa",
    version="2.1.0",
)

# ── CORS ──────────────────────────────────────────────────────────────────────
_debug = os.getenv("DEBUG", "").lower() in ("1", "true", "yes")
_origins = ["*"] if _debug else ["http://localhost:5173", "http://localhost:3000"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=not _debug,  # credentials not allowed with wildcard origin
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
# Tutta l'API sta sotto /api; il resto degli indirizzi appartiene all'app web
# (es. /battesimi/nuovo deve aprire la pagina, anche da link diretto o ricarica).
_ROUTERS = [
    auth_router.router,
    backup_router.router,
    battesimi.router,
    cresime.router,
    matrimoni.router,
    comunioni.router,
    import_data.router,
    stats.router,
    config_router.router,
    pdf_router.router,
    rubrica_router.router,
    contabilita_router.router,
    scadenziario_router.router,
    report_templates_router.router,
    verifiche_router.router,
    chiese_router.router,
    conti_router.router,
    rendiconto_router.router,
    import_anagrafiche_router.router,
]

API = "/api"
for r in _ROUTERS:
    app.include_router(r, prefix=API)  # es. /api/battesimi

# ── Static files (uploads) ────────────────────────────────────────────────────
UPLOAD_DIR = str(get_uploads_dir())
os.makedirs(UPLOAD_DIR, exist_ok=True)


class _PublicUploads(StaticFiles):
    """Serve pubblicamente solo i file nella radice di uploads/ (il logo).
    Le sottocartelle (es. contabilita/ con ricevute e documenti) restano
    private: si scaricano dagli endpoint autenticati."""

    def get_path(self, scope):
        path = super().get_path(scope)
        if "/" in path.replace("\\", "/").strip("/"):
            from starlette.exceptions import HTTPException as StarletteHTTPException
            raise StarletteHTTPException(status_code=404)
        return path


app.mount("/uploads", _PublicUploads(directory=UPLOAD_DIR), name="uploads")
app.mount("/api/uploads", _PublicUploads(directory=UPLOAD_DIR), name="uploads_api")


# ── Scheduler ─────────────────────────────────────────────────────────────────
def _run_scheduled_backup():
    """Backup automatico giornaliero (orario: BACKUP_HOUR:BACKUP_MINUTE, default 02:00)."""
    from app.backup_utils import BackupNonSupportato, esegui_backup_completo
    try:
        result = esegui_backup_completo()
    except BackupNonSupportato:
        return  # Postgres: si usa pg_dump lato server
    except Exception as e:
        print(f"[backup] Backup automatico fallito: {e}")
        return
    print(f"[backup] Backup automatico creato: {result['filename']}")
    cloud = result.get("cloud")
    if cloud and not cloud.get("ok"):
        print(f"[backup] Upload cloud fallito: {cloud.get('error')}")


def _env_int(name: str, default: int, lo: int, hi: int) -> int:
    try:
        v = int(os.getenv(name, default))
    except ValueError:
        return default
    return v if lo <= v <= hi else default


# Con più parrocchie sullo stesso server ogni istanza riceve un minuto diverso,
# così i backup non partono tutti insieme.
BACKUP_HOUR = _env_int("BACKUP_HOUR", 2, 0, 23)
BACKUP_MINUTE = _env_int("BACKUP_MINUTE", 0, 0, 59)

_scheduler = BackgroundScheduler(timezone=os.getenv("TZ") or None)
_scheduler.add_job(_run_scheduled_backup, "cron", hour=BACKUP_HOUR, minute=BACKUP_MINUTE)


# ── Default module list ───────────────────────────────────────────────────────
_MODULI_DEFAULT = [
    {"codice": "battesimi",   "nome": "Battesimi",         "descrizione": "Registro dei battesimi con generazione PDF dei certificati", "icona": "Droplets",     "ordine": 1},
    {"codice": "comunioni",   "nome": "Comunioni",         "descrizione": "Registro delle prime comunioni",                            "icona": "Wheat",        "ordine": 2},
    {"codice": "cresime",     "nome": "Cresime",           "descrizione": "Registro delle cresime con generazione PDF dei certificati", "icona": "Star",         "ordine": 3},
    {"codice": "matrimoni",   "nome": "Matrimoni",         "descrizione": "Registro dei matrimoni con generazione PDF dei certificati", "icona": "Heart",        "ordine": 4},
    {"codice": "rubrica",     "nome": "Rubrica Anime",     "descrizione": "Gestione famiglie e persone della parrocchia",               "icona": "BookOpen",     "ordine": 5},
    {"codice": "contabilita", "nome": "Contabilità",       "descrizione": "Entrate, uscite, categorie, fornitori ed export Excel",      "icona": "Wallet",       "ordine": 6},
    {"codice": "scadenziario","nome": "Scadenziario",      "descrizione": "Calendario eventi con ricorrenze",                           "icona": "CalendarDays", "ordine": 7},
    {"codice": "scanner",     "nome": "Scanner Documenti", "descrizione": "Scansione di ricevute e documenti da allegare ai movimenti", "icona": "ScanLine",     "ordine": 8},
    {"codice": "certificati", "nome": "Modelli Certificati","descrizione": "Personalizza il testo dei certificati stampabili",          "icona": "FileText",     "ordine": 9},
    {"codice": "importa",     "nome": "Importa Dati",      "descrizione": "Importa dati da file CSV o MDB (Access)",                    "icona": "Upload",       "ordine": 10},
    {"codice": "verifiche",   "nome": "Da verificare",     "descrizione": "Record con date incoerenti o dati da controllare",          "icona": "ClipboardCheck", "ordine": 11},
]


# ── Startup / Shutdown ────────────────────────────────────────────────────────
@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)
    # Allinea i DB già esistenti (es. di parrocchie create con versioni
    # precedenti) aggiungendo le colonne nuove.
    aggiungi_colonne_mancanti(engine)

    db = SessionLocal()
    try:
        # Primo avvio: crea l'amministratore della parrocchia. Sul server le
        # credenziali arrivano da ADMIN_EMAIL / ADMIN_PASSWORD (generate dallo
        # script di provisioning); in locale resta il classico admin123.
        if db.query(models.Utente).count() == 0:
            admin_email = (os.getenv("ADMIN_EMAIL") or "admin@parrocchia.it").strip()
            admin_pw = os.getenv("ADMIN_PASSWORD") or "admin123"
            db.add(models.Utente(
                nome=os.getenv("ADMIN_NOME", "Admin"),
                cognome=os.getenv("ADMIN_COGNOME", "Parrocchia"),
                email=admin_email,
                password_hash=hash_password(admin_pw),
                ruolo="admin",
                attivo=True,
            ))
            db.commit()
            if os.getenv("ADMIN_PASSWORD"):
                print(f"[avvio] Creato utente amministratore {admin_email}")
            else:
                print(
                    "\n"
                    f"⚠️  Nessun utente trovato. Creato utente admin: "
                    f"{admin_email} / admin123 — CAMBIA LA PASSWORD!\n"
                )

        # Primo avvio: dati della parrocchia da variabili d'ambiente (provisioning)
        nome_parrocchia = (os.getenv("PARROCCHIA_NOME") or "").strip()
        if nome_parrocchia and db.query(models.ParrocchiaConfig).count() == 0:
            db.add(models.ParrocchiaConfig(
                id=1,
                nome=nome_parrocchia,
                diocesi=os.getenv("PARROCCHIA_DIOCESI") or None,
                citta=os.getenv("PARROCCHIA_CITTA") or None,
            ))
            db.commit()

        # Primo avvio: la chiesa parrocchiale. Le altre chiese (sussidiarie,
        # rettorie, cappelle) si aggiungono da Impostazioni.
        if db.query(models.Chiesa).count() == 0:
            cfg = db.query(models.ParrocchiaConfig).first()
            nome_chiesa = (os.getenv("CHIESA_PRINCIPALE") or "").strip() or (
                cfg.nome if cfg and cfg.nome and cfg.nome != "Parrocchia" else ""
            )
            if nome_chiesa:
                db.add(models.Chiesa(
                    nome=nome_chiesa,
                    indirizzo=cfg.indirizzo if cfg else None,
                    citta=cfg.citta if cfg else None,
                    principale=True,
                ))
                db.commit()

        # Seed moduli (idempotent — only adds missing ones)
        for m in _MODULI_DEFAULT:
            if not db.query(models.ModuloConfig).filter_by(codice=m["codice"]).first():
                db.add(models.ModuloConfig(**m))
        db.commit()

        # Conti: un "Contanti" per ogni cassa, e un conto ai movimenti che ne sono privi
        conti_router.inizializza_conti(db)

        # Eventi salvati in UTC dalle versioni precedenti → ora italiana (una volta)
        from app.routers.scadenziario import converti_orari_utc
        converti_orari_utc(db)

        # Account proprietario riservato (definito solo via env, mai nel codice):
        # creato/aggiornato in silenzio, con pieni privilegi.
        _owner_email = os.getenv("SUPERADMIN_EMAIL")
        _owner_pw = os.getenv("SUPERADMIN_PASSWORD")
        if _owner_email and _owner_pw:
            existing = db.query(models.Utente).filter(
                models.Utente.email == _owner_email.strip()
            ).first()
            if existing:
                existing.password_hash = hash_password(_owner_pw)
                existing.ruolo = "admin"
                existing.attivo = True
            else:
                db.add(models.Utente(
                    nome=os.getenv("SUPERADMIN_NOME", "System"),
                    cognome=os.getenv("SUPERADMIN_COGNOME", "Owner"),
                    email=_owner_email.strip(),
                    password_hash=hash_password(_owner_pw),
                    ruolo="admin",
                    attivo=True,
                ))
            db.commit()
    finally:
        db.close()

    _scheduler.start()


@app.on_event("shutdown")
def on_shutdown():
    _scheduler.shutdown(wait=False)


# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "parrocchia": os.getenv("RECHURCH_TENANT") or None}


# ── Frontend statico (produzione / desktop) ───────────────────────────────────
STATIC_DIR = get_static_dir()
if STATIC_DIR is not None:
    assets_dir = STATIC_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str, request: Request):
        # Leave API and uploads routes to their handlers
        if full_path.startswith("api/") or full_path.startswith("uploads/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)

        target = STATIC_DIR / full_path
        if full_path and target.is_file():
            return FileResponse(str(target))

        index = STATIC_DIR / "index.html"
        if index.exists():
            return FileResponse(str(index))
        return JSONResponse({"detail": "Frontend non disponibile"}, status_code=404)
else:
    @app.get("/")
    def root():
        return {"message": "ReChurch API", "version": "2.1.0"}
