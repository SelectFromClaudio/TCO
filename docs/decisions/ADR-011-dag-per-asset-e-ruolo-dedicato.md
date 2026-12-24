# ADR-011: DAG collegati dagli asset e ruolo AWS dedicato

**Stato:** accettata. Aggiorna [ADR-002](ADR-002-airflow.md) e [ADR-007](ADR-007-l0-su-s3.md).

**Contesto.** Un solo DAG estraeva i dati MIMIT e lanciava tutto dbt in un task. Se la fonte serviva un file vecchio il run risultava riuscito, un errore in L3 faceva ripetere tutto e i giorni persi si recuperavano solo a mano. Airflow gira sul computer dell'utente.

**Decisione.**
- **Un solo DAG scrive in DuckDB**, che accetta un solo scrittore. Le estrazioni aggiornano l'asset `tco://l0/mimit`; `L1_L3_TCO` parte quando l'asset cambia, un run alla volta.
- **Caricamenti e build mai insieme.** Condividono un pool con un posto solo, e un caricamento cede il posto se una build è a metà. Senza questa regola la build partita durante l'archivio trovava prezzi senza la loro anagrafica e falliva per troppi scarti (24 dicembre 2026). L'archivio carica prima le anagrafiche, così anche un caricamento interrotto resta coerente.
- **Un task per passo:** `RF`, `SNAPSHOT`, `L1`, `L2`, `L3`, ognuno con i suoi test. Un test su più layer gira nell'ultimo che usa (`--indirect-selection buildable`). La CI confronta la build a passi con quella intera: stessi nodi, stesse righe.
- **Retry solo dove aiutano:** rete e lettura di L0. Un test fallito darebbe lo stesso esito.
- **Freschezza:** il MIMIT pubblica al mattino il file con la data del giorno prima. Se la data è più vecchia, il comando esce con codice 3 e Airflow riprova per tre ore.
- **Archivio trimestrale** ogni lunedì, perché la data di pubblicazione non è annunciata. Se il file manca (HTTP 404) o è già caricato, il task è saltato (codice 99) e la build non parte.
- **Anagrafiche in ritardo:** lo snapshot SCD2 procede solo in avanti. Se arriva un'estrazione più vecchia dell'ultima storicizzata, lo snapshot si ricostruisce da L0.
- **Avvisi:** un webhook in formato Slack, solo dopo l'ultimo tentativo. Il messaggio contiene DAG, task e ora; l'indirizzo sta in una variabile d'ambiente.
- **Accesso ad AWS:** il ruolo `tco-pipeline` legge e scrive solo in `raw/` e non può cancellare. Lo assume la sessione di `aws login`, che per questo progetto AWS dura fino a 90 giorni; le credenziali durano un'ora e si rinnovano da sole.

**Alternative scartate.**
- *Chiavi statiche di uno IAM user*: un segreto senza scadenza sul computer.
- *IAM Roles Anywhere*: bloccato dalle policy gestite di questo progetto AWS.
- *`catchup`*: l'URL giornaliero serve solo l'ultimo file.

**Conseguenze.** Circa ogni tre mesi serve un nuovo `aws login`; se manca, il task fallisce e lo dice nel log. Con il computer spento non parte nulla: alla riaccensione gira l'ultimo giorno previsto, gli altri arrivano con l'archivio.
