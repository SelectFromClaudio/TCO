# ADR-004: EEA offline, modelli provati su un campione sintetico

**Stato:** aperta, in attesa della fonte. Nel frattempo vale la guida CO₂ del MIMIT ([ADR-012](ADR-012-guida-co2-come-riserva.md)).

**Contesto.** Il 23/12/2026 Discodata, il servizio dati dell'EEA, risponde HTTP 503 con una pagina di disservizio. Non ho trovato un canale alternativo ufficiale.

**Decisione.** Il modulo e i modelli EEA esistono e girano nei test su sette veicoli **inventati**, con `CD_SORGENTE = 'EEA_CAMPIONE'`. Nel progetto reale sono spenti (`eea_attiva: false`).

**Che cosa non è verificato.** Nomi delle colonne, unità del consumo e valori di alimentazione vengono dalla documentazione e dalla conoscenza del dataset, non da una risposta reale. Se mancano colonne il caricamento si ferma con un errore.

**Per chiudere:**
1. `uv run tco-ingest eea`
2. controllare colonne, unità e quota di scarti;
3. confrontare consumi e CO₂ con la guida MIMIT su alcuni modelli presenti in entrambe;
4. impostare `eea_attiva: true` in `dbt_project.yml`: il catalogo passa a EEA, gli scenari con un codice MIMIT continuano a funzionare.

La query raggruppa le immatricolazioni per configurazione di veicolo: servono i veicoli distinti, non una riga per auto venduta.
