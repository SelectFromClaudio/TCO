# ADR-005: regole fiscali solo nei seed

**Stato:** accettata.

**Decisione.** Due seed con validità riferita al periodo d'imposta:
- `RF_REGIME_FRINGE_BENEFIT`: quale regime si applica, in base alle date di ordine e concessione;
- `RF_REGOLA_FRINGE_BENEFIT`: percentuali, fasce di CO2, percorrenza convenzionale e maggiorazioni.

La macro `regola_fringe_benefit` contiene solo la logica di calcolo. Diciotto casi noti la verificano a ogni build.

**Limiti.**
- Si parte dal periodo d'imposta 2026. Per il 2025 il rapporto tra circolare 10/E e nuovo testo è da chiarire.
- Fuori dai due regimi vale il "valore normale", che richiede dati sull'uso privato: il risultato è null, mai zero.
