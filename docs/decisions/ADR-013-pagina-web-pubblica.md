# ADR-013: pagina web pubblica con DuckDB nel browser

**Stato:** accettata il 25 dicembre 2026. Dove si calcolano i dati è cambiato con [ADR-014](ADR-014-job-giornaliero-su-lambda.md): il percorso descritto in «Aggiornamento quotidiano» resta come riserva. Con [ADR-015](ADR-015-chat-della-pagina.md) la pagina può contattare anche l'indirizzo della chat.

**Contesto.** I risultati si vedevano solo installando il progetto. Serve una pagina pubblica, a costo zero, con i prezzi, un calcolatore del TCO e le query della guida.

**Decisione.**
- **GitHub Pages**, senza server. I dati stanno in un file DuckDB ridotto, letto nel browser da DuckDB-Wasm. Prezzi e grafici usano un piccolo JSON; il motore (circa 10 MB con i dati) si scarica solo aprendo calcolatore o query.
- **Nessuna copia delle regole.** `scripts/esporta_pagina.py` compila con dbt i modelli degli scenari e la pagina esegue quell'SQL sui valori del modulo. A ogni CI i risultati si confrontano con dbt, al centesimo.
- **Elenco esplicito delle tabelle pubblicate** (`PUBLIC` nello script). Gli scenari non ci sono e il job pubblico non li carica. I prezzi scartati escono senza l'impianto.
- **Nessun dato inviato.** Librerie e carattere sono serviti dal nostro sito, a versione fissa e con hash verificato. Una Content Security Policy vieta di contattare altri siti, anche al processo di DuckDB. Un test lo verifica.
- **Query pronte, senza console SQL.** Chi visita sceglie una domanda e può leggerne l'SQL, non scriverne altro. Per le domande libere c'è la chat (ADR-015).
- **Senza framework e senza Node.js:** HTML, CSS e JavaScript, grafici in SVG. La pagina si costruisce con lo stesso ambiente Python del progetto.
- **Aspetto (rivisto il 25 dicembre 2026).** Una fascia bassa con il titolo apre ogni sezione e un solo elemento per pagina risalta. Le regioni sono una mappa a riquadri disegnata a mano: ogni regione ha lo stesso spazio e non serve una fonte geografica in più. I nomi per esteso e i valori esatti restano nella tabella sotto i grafici.

**Aggiornamento quotidiano.** `.github/workflows/pagina.yml` riprende lo storico **dalla pagina pubblicata**, aggiunge il giorno nuovo e ripubblica. Un giorno ripetuto sostituisce il precedente. Il trimestre chiuso si carica dall'archivio appena esce. Se lo storico non si legge, ha colonne diverse o è più recente dei dati nuovi, il job si ferma e la pagina online resta quella di prima.

**Limiti.**
- DuckDB-Wasm segue la versione 1.5, il progetto la 2.0: il file si scrive nel formato 1.5 e il confronto in CI scopre eventuali differenze.
- Le query della guida non possono usare estensioni di DuckDB (fusi orari, lettura di JSON): la pagina non le scarica.
- Lo storico conserva la classificazione del giorno in cui è stato caricato. Se cambiano `RF_PROVINCIA`, `RF_CARBURANTE` o le colonne dei prezzi, il job va rilanciato con `da_zero`: riparte dall'ultimo archivio trimestrale e **perde i giorni non coperti**, finché non esce l'archivio successivo. Con ADR-014 questo vale solo per il percorso solo GitHub: su AWS si riparte dall'intero L0.
- GitHub sospende i job programmati dopo 60 giorni senza attività nel repository.
