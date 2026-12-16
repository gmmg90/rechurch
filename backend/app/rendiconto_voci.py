"""Voci del rendiconto amministrativo diocesano (modello dell'Arcidiocesi di Agrigento).

Ogni categoria contabile può essere collegata a una voce (``voce_rendiconto``).
Le categorie non collegate finiscono in "Altre entrate" (9) o "Altre spese" (32),
con il loro nome come dettaglio.
"""

# codice, tipo, numero stampato, testo ufficiale, nome breve per la categoria, sezione
# sezione: "ord" = entrate/uscite ordinarie, "giro" = partite di giro
VOCI = [
    ("E1", "entrata", "1", "Offerte in occasione di matrimoni, funerali, battesimi, prime comunioni e cresime",
     "Offerte per sacramenti e funerali", "ord"),
    ("E2", "entrata", "2", "Offerte da cassette in chiesa e da lampade votive",
     "Offerte cassette e lampade votive", "ord"),
    ("E3", "entrata", "3", "Offerte varie", "Offerte varie", "ord"),
    ("E4", "entrata", "4", "Questue in chiesa", "Questue in chiesa", "ord"),
    ("E5", "entrata", "5", "Questue fuori chiesa", "Questue fuori chiesa", "ord"),
    ("E6", "entrata", "6", "Utile da attività autonome (lotterie, vendita giornali, pellegrinaggi, ecc.)",
     "Utile da attività autonome", "ord"),
    ("E7", "entrata", "7", "Interessi netti attivi su depositi", "Interessi attivi su depositi", "ord"),
    ("E8", "entrata", "8", "Canoni attivi (fitti terreni, fabbricati, ecc.)", "Canoni attivi (fitti)", "ord"),
    ("E9", "entrata", "9", "Altre entrate", "Altre entrate", "ord"),
    ("E10", "entrata", "10", "Vendita beni immobili", "Vendita beni immobili", "ord"),
    ("E11", "entrata", "11", "Contributi straordinari (Diocesi, altri enti)", "Contributi straordinari", "ord"),
    ("E12", "entrata", "12", "Offerte pro costruzione o restauro chiesa e locali parrocchiali",
     "Offerte pro restauro chiesa e locali", "ord"),
    ("E13", "entrata", "13", "Feste esterne", "Feste esterne (entrate)", "ord"),
    ("E14", "entrata", "14", "Offerte per i poveri", "Offerte per i poveri", "ord"),
    ("E15", "entrata", "15", "Interessi su depositi per legati", "Interessi su depositi per legati", "giro"),
    ("E16.1", "entrata", "16.1", "Caritas (Avvento, Quaresima, ecc.)", "Colletta Caritas", "giro"),
    ("E16.2", "entrata", "16.2", "Giornata infanzia missionaria", "Colletta Infanzia missionaria", "giro"),
    ("E16.3", "entrata", "16.3", "Giornata per i malati di lebbra", "Colletta malati di lebbra", "giro"),
    ("E16.4", "entrata", "16.4", "Giornata pro Seminario", "Colletta pro Seminario", "giro"),
    ("E16.5", "entrata", "16.5", "Giornata per i Luoghi Santi", "Colletta Luoghi Santi", "giro"),
    ("E16.6", "entrata", "16.6", "Giornata per l'Università Cattolica", "Colletta Università Cattolica", "giro"),
    ("E16.7", "entrata", "16.7", "Giornata per la carità del Papa", "Colletta carità del Papa", "giro"),
    ("E16.8", "entrata", "16.8", "Giornata missionaria mondiale", "Colletta Giornata missionaria", "giro"),
    ("E16.9", "entrata", "16.9", "Giornata delle migrazioni", "Colletta Giornata migrazioni", "giro"),
    ("E16", "entrata", "16", "Altre collette nazionali e diocesane", "Altre collette", "giro"),
    ("E17", "entrata", "17", "Altre partite di giro", "Altre partite di giro (entrate)", "giro"),

    ("U18", "uscita", "18", "Manutenzione e conduzione ordinaria fabbricati e terreni",
     "Manutenzione ordinaria", "ord"),
    ("U19", "uscita", "19", "Manutenzione straordinaria fabbricati e terreni", "Manutenzione straordinaria", "ord"),
    ("U20", "uscita", "20", "Imposte e tasse", "Imposte e tasse", "ord"),
    ("U21", "uscita", "21", "Canoni passivi (fitti fabbricati, ecc.)", "Canoni passivi (fitti)", "ord"),
    ("U22", "uscita", "22", "Remunerazione al parroco o al rettore", "Remunerazione parroco/rettore", "ord"),
    ("U23", "uscita", "23", "Remunerazione al vicario parrocchiale o ad altri sacerdoti",
     "Remunerazione vicario e sacerdoti", "ord"),
    ("U24", "uscita", "24", "Remunerazione al sacrista o ad altro personale dipendente",
     "Remunerazione sacrista e personale", "ord"),
    ("U25", "uscita", "25", "Oneri previdenziali e assistenziali", "Oneri previdenziali", "ord"),
    ("U26", "uscita", "26", "Utenze: corrente elettrica, telefono, gas, acqua", "Utenze", "ord"),
    ("U27", "uscita", "27", "Assicurazioni", "Assicurazioni", "ord"),
    ("U28", "uscita", "28", "Spese ordinarie per il culto (ostie, vino, cera, fiori, ecc.)",
     "Spese per il culto", "ord"),
    ("U29", "uscita", "29", "Spese per attività pastorali", "Attività pastorali", "ord"),
    ("U30", "uscita", "30", "Cancelleria, stampati e materiali di consumo", "Cancelleria e stampati", "ord"),
    ("U31", "uscita", "31", "Spese bancarie", "Spese bancarie", "ord"),
    ("U32", "uscita", "32", "Altre spese", "Altre spese", "ord"),
    ("U33", "uscita", "33", "Contributo annuo alla Diocesi", "Contributo annuo alla Diocesi", "ord"),
    ("U34", "uscita", "34", "Acquisto immobili", "Acquisto immobili", "ord"),
    ("U35", "uscita", "35", "Acquisto mobili, arredi, suppellettile, attrezzature e macchinari",
     "Acquisto mobili e attrezzature", "ord"),
    ("U36", "uscita", "36", "Spese per oratorio e Grest", "Oratorio e Grest", "ord"),
    ("U37", "uscita", "37", "Ammortamento mutui", "Ammortamento mutui", "ord"),
    ("U38", "uscita", "38", "Spese per feste esterne", "Feste esterne (spese)", "ord"),
    ("U39", "uscita", "39", "Interventi caritativi", "Interventi caritativi", "ord"),
    ("U40", "uscita", "40", "Soddisfazione legati", "Soddisfazione legati", "giro"),
    ("U41", "uscita", "41", "Collette nazionali e diocesane (versate)", "Versamento collette", "giro"),
    ("U42", "uscita", "42", "Altre partite di giro", "Altre partite di giro (uscite)", "giro"),
]

VOCE = {v[0]: {"codice": v[0], "tipo": v[1], "numero": v[2], "testo": v[3], "nome": v[4], "sezione": v[5]}
        for v in VOCI}
ALTRE = {"entrata": "E9", "uscita": "U32"}
# Giroconti da/verso conti fuori dal rendiconto (es. una chiesa che versa alla parrocchia)
TRASFERIMENTI = {"entrata": "E17", "uscita": "U42"}


def voce_valida(codice, tipo: str) -> bool:
    return codice is None or (codice in VOCE and VOCE[codice]["tipo"] == tipo)


CAMPI_FUORI_CASSA = ("crediti", "debiti", "titoli")


def serializza_fuori_cassa(valori: dict) -> dict:
    """Crediti, debiti e titoli si salvano come JSON (righe vuote scartate)."""
    import json
    for k in CAMPI_FUORI_CASSA:
        if k in valori:
            righe = [r for r in (valori[k] or [])
                     if (r.get("descrizione") or "").strip() or float(r.get("importo") or 0)]
            valori[k] = json.dumps([{"descrizione": (r.get("descrizione") or "").strip(),
                                     "importo": str(r.get("importo") or 0)} for r in righe]) if righe else None
    return valori
