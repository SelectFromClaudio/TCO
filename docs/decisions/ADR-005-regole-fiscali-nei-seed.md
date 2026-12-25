# ADR-005: regole fiscali solo nei seed

**Stato:** accettata.

**Decisione.** Due seed con validità riferita al periodo d'imposta:
- `RF_REGIME_FRINGE_BENEFIT`: quale regime si applica, in base alle date di ordine e concessione;
- `RF_REGOLA_FRINGE_BENEFIT`: percentuali, fasce di CO2, percorrenza convenzionale e maggiorazioni.

La macro `regola_fringe_benefit` contiene solo la logica di calcolo. Diciotto casi noti la verificano a ogni build.

**Validità (aggiornamento del 25/12/2026).** La fine è inclusa e sempre compilata: `9999-12-31` solo per le norme senza scadenza. I valori annuali o da riverificare finiscono con il periodo verificato, anche senza una riga successiva: per un anno non ancora controllato il risultato resta null, invece di usare in silenzio regole vecchie. Il test `validita_rf` blocca la build se due righe della stessa regola si sovrappongono, `fasce_complete` se manca una fascia. Procedura: [aggiornamento-rf.md](../aggiornamento-rf.md).

**Limiti.**
- Si parte dal periodo d'imposta 2026. Per il 2025 il rapporto tra circolare 10/E e nuovo testo è da chiarire.
- Fuori dai due regimi vale il "valore normale", che richiede dati sull'uso privato: il risultato è null, mai zero.
