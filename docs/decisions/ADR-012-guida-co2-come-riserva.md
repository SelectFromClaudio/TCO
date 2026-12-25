# ADR-012: la guida CO₂ del MIMIT come riserva di EEA

**Stato:** accettata il 25 dicembre 2026. Completa l'[ADR-004](ADR-004-eea-offline.md).

**Contesto.** Consumi ed emissioni per modello dovevano arrivare da EEA, che è offline. La [guida del MIMIT](https://www.mimit.gov.it/images/stories/normativa/allegati/Guida_CO2_ed_2025.pdf) riporta i valori dichiarati dai costruttori per ogni versione in vendita. JRC-IDEES e ISPRA pubblicano solo medie, non modelli.

**Decisione.**
- **EEA resta la fonte principale**: parte dalle auto immatricolate e riporta potenza e numero di immatricolazioni. La guida si usa finché `eea_attiva` è `false`.
- **Il catalogo `DM_VEICOLO` ha una sola fonte alla volta.** I nomi dei modelli sono scritti in modo diverso e un abbinamento automatico potrebbe scambiare due versioni.
- La guida è un seed, `RF_VEICOLO_MIMIT`, per gli stessi motivi dei costi ACI (ADR-010). Gli errori della fonte restano nel seed e vanno in quarantena in `SC_RF_VEICOLO_MIMIT`.
- Il codice `CD_VEICOLO` indica edizione, pagina e riga del PDF: ogni valore si ritrova nella fonte.
- Se la guida dà un intervallo vale il **massimo**; il minimo resta in una colonna a parte.
- Lo scenario può contenere `CD_VEICOLO`, che riempie alimentazione, carburante, consumo e CO₂ lasciati vuoti. Un valore scritto dall'utente ha la precedenza. `CD_ORIGINE_CONSUMO` dice da dove viene il consumo.
- Un codice MIMIT resta valido anche con EEA accesa e con le edizioni successive.

**Controllo della CO₂.** CO₂ e litri consumati sono proporzionali. I fattori in `dbt_project.yml` sono le mediane della guida stessa e servono solo a trovare i refusi: oltre il 10% di scarto, arrotondamenti esclusi, l'auto va in quarantena. Non correggono nulla.

**Edizione 2025.** 2.347 auto: 2.319 valide e 28 in quarantena (16 con CO₂ incoerente, 6 con minimo e massimo invertiti, 3 con alimentazione non gestita, 2 fuori intervallo, 1 senza CO₂). La lettura coincide con una seconda fatta con un altro programma, tranne due righe con celle spezzate, controllate sul PDF; 54 righe di sei pagine sono state controllate a vista.

**Limiti.**
- Valori di omologazione, di solito più bassi di quelli reali.
- L'introduzione della guida parla di dati al 30 settembre 2023, ma ci sono modelli usciti dopo: la data vera non è chiara.
- Mancano potenza e immatricolazioni. Alcuni nomi si ripetono: cambia solo la pagina.
- Le auto uscite dopo l'edizione si scrivono a mano nello scenario.
- Se cambia l'impaginazione, lo script si ferma e va adattato.
