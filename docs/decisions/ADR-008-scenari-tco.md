# ADR-008: scenari di TCO

**Stato:** accettata.

**Contesto.** Il costo dell'auto dipende da canone, retribuzione e uso: dati che il progetto non può né deve stimare.

**Decisione.**
- Gli scenari arrivano da un CSV dell'utente e seguono i layer delle altre fonti: L0 append-only, controlli, quarantena con motivo.
- Il netto del dipendente si calcola **due volte**, con e senza auto. La differenza include l'effetto su contributi, scaglioni e detrazioni, che un'aliquota marginale fissa perderebbe.
- Le aliquote contributive sono input, perché variano per settore e inquadramento. Nei seed ci sono solo i limiti INPS.
- Quando una regola non copre il caso, il risultato è null e `DE_MOTIVO_ESCLUSIONE` dice perché.
- I modelli si accendono solo se in L0 c'è almeno uno scenario (`TCO_SCENARI_ATTIVI`, impostata da `scripts/build.sh`).

**Verifica.** Dodici casi del netto calcolati a mano in dbt e un ricalcolo completo in Python (`tests/confronto_tco.py`), che ripete le regole di proposito e non legge i seed.

**Conseguenze.** Vicino a 20.000 e 25.000 euro di reddito il dipendente può guadagnarci qualche decina di euro: è l'effetto reale delle soglie, non un errore. Le regole vanno aggiornate ogni anno.
