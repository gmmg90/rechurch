# ReChurch

Gestione parrocchiale completa — sostituisce il vecchio database Access con una
web app moderna, utilizzabile sia come **applicazione desktop** (installabile sul
PC della parrocchia) sia come **web app accessibile da fuori**, dallo stesso codice.

## Funzionalità

- **Sacramenti**: Battesimi, Comunioni, Cresime, Matrimoni — registro con ricerca,
  filtri per anno e generazione **PDF dei certificati**.
- **Modelli Certificati**: personalizzazione del testo dei certificati con segnaposti
  e anteprima live.
- **Rubrica Anime**: famiglie e persone della parrocchia, con collegamento ai sacramenti.
- **Contabilità**: entrate/uscite per anno contabile, conti (contanti e banche) per ogni cassa,
  giroconti, riporto automatico e chiusura dell'anno, rendiconto annuale in PDF, categorie,
  fornitori, allegati (foto/documenti), export Excel.
- **Scadenziario**: calendario eventi con ricorrenze.
- **Scanner Documenti**: acquisizione ricevute/documenti da fotocamera (mobile).
- **Più chiese per parrocchia**: chiesa parrocchiale, sussidiarie e cappelle, ognuna con
  registri numerati per anno, cassa, eventi e certificati propri; utenti limitati a una chiesa.
- **Multi-parrocchia su server** (Kimsufi/OVH): un database per parrocchia, HTTPS automatico,
  pannello web del gestore con verifica in due passaggi (OTP).
- **Amministrazione**: attiva/disattiva moduli, statistiche, compleanni e anniversari.
- **Import da Access**: migrazione one-shot dal vecchio archivio `.accdb`.
- **Utenti e ruoli** (admin/segreteria/economo/lettura) con login JWT — disattivabile
  in modalità desktop.
- **Backup** automatico giornaliero, locale e opzionalmente su **Google Drive/Dropbox**.

## Stack

- **Backend**: FastAPI + SQLAlchemy 2.0 + SQLite (o Postgres in cloud)
- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS + TanStack Query
- **PDF**: ReportLab · **Packaging desktop**: PyInstaller + Inno Setup

## Avvio in sviluppo

**Windows, a un clic:** doppio clic su `avvia-windows.bat` nella cartella del progetto.
Installa le dipendenze, avvia backend e frontend in due finestre e apre il browser
su <http://localhost:5173>. Per fermare l'app chiudi le due finestre.

Oppure manualmente — backend:
```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Frontend (in un secondo terminale):
```bash
cd frontend
npm install
npm run dev
```

Apri <http://localhost:5173>. Al primo avvio viene creato l'utente
**`admin@parrocchia.it` / `admin123`** (cambia subito la password).

## Modalità d'uso

| Modalità | Guida | Login |
|----------|-------|-------|
| Sviluppo | sopra | attivo |
| **Desktop** (PC parrocchia, installer Windows) | [BUILD.md](BUILD.md) | disattivato in locale |
| **Web** (accessibile da fuori, deploy gratuito) | [DEPLOY.md](DEPLOY.md) | attivo |
| **Server dedicato multi-parrocchia** (Kimsufi/OVH, un DB per parrocchia) | [DEPLOY-KIMSUFI.md](DEPLOY-KIMSUFI.md) | attivo |
| **Backup su cloud** (Google Drive/Dropbox) | [DEPLOY.md](DEPLOY.md#2-backup-automatico-su-cloud) | — |

## Struttura

```
backend/          FastAPI (app/), packaging desktop (launcher.py, rechurch.spec)
frontend/         React + Vite
installer/         Inno Setup (installer Windows)
Dockerfile         immagine per il deploy cloud / server
deploy/            multi-parrocchia su server dedicato (rechurch.sh, kimsufi-setup.sh)
render.yaml        blueprint deploy gratuito (Render)
BUILD.md           build dell'app desktop Windows
DEPLOY.md          deploy web gratuito + backup cloud
DEPLOY-KIMSUFI.md  più parrocchie su un server Kimsufi/OVH
```
