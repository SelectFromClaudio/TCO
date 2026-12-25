# ADR-014: job giornaliero su AWS Lambda

**Stato:** accettata il 25 dicembre 2026. Modifica l'aggiornamento quotidiano di [ADR-013](ADR-013-pagina-web-pubblica.md).

**Contesto.** Il job della pagina girava tutto su GitHub Actions: i file originali del MIMIT non venivano conservati e lo storico viveva solo nella pagina pubblicata. Servono L0 su S3 e una base per il futuro bot AI, a meno di 1 $ al mese.

**Decisione.**

```
10:15 in Italia   Scheduler → Lambda: MIMIT → S3 raw/ → dbt → S3 pagina/
09:37 UTC         GitHub: dati da S3 → test nel browser → pubblicazione
a ogni merge      GitHub: nuova immagine → Lambda → test → pubblicazione
```

- **Lambda con immagine container** (`infra/lambda/`): 3 GB di memoria (il massimo di questo progetto AWS), 10 GB di disco, massimo 15 minuti. Usa gli stessi script del progetto.
- **dbt senza memoria condivisa.** Lambda non ha `/dev/shm` e dbt si blocca creando i lock di `multiprocessing`. Nell'immagine il comando `dbt` li sostituisce con quelli di `threading`: dbt li condivide solo fra thread. La CI esegue l'immagine con gli stessi limiti e confronta ogni tabella pubblicata con il calcolo normale.
- **Risultati separati.** Ogni esecuzione scrive in una sua cartella; `pagina/ultimo.json`, scritto per ultimo, indica quella valida. Due esecuzioni insieme non si mescolano. Le cartelle scadono dopo 30 giorni, `raw/` mai.
- **Solo i giorni nuovi.** Ogni giorno Lambda calcola i dati appena scaricati e li unisce all'ultimo risultato su S3 (se manca o è scaduto, alla pagina pubblicata). I file originali vanno comunque in `raw/`. Ricalcolare tutto L0 ogni volta non regge: ogni estrazione dell'anagrafica costa circa 10 secondi e la memoria era già al limite con 94 giorni.
- **Ricalcolo completo a richiesta** (`da_zero`), dall'intero L0 su S3. Serve se cambiano le province, i carburanti o le colonne dei prezzi.
- **GitHub decide se i dati sono buoni.** Devono essere di oggi e dello stesso commit, altrimenti esegue la funzione una volta. Se un giorno o un trimestre già online sparisse, non pubblica.
- **Nessuna chiave salvata.** GitHub ottiene credenziali di un'ora (OIDC), solo per questo repository, il branch `main` e il job della pagina. Può aggiornare ed eseguire la funzione e leggere `pagina/`, non `raw/`.
- **Scenari esclusi.** Il ruolo di Lambda ha un divieto esplicito su `raw/T_UTENTE_SCENARIO/` e i loro modelli restano spenti.
- **Uscita di sicurezza.** Senza il secret `AWS_RUOLO`, o scegliendo `origine: github` nell'avvio manuale, il job calcola tutto su GitHub come prima.

**Alternative scartate.**
- *Fargate*: non richiede la correzione per dbt, ma non ha una quota gratuita permanente e serve configurare la rete.
- *Athena o Redshift per le trasformazioni*: riscriverebbero ciò che dbt e DuckDB fanno già nello stesso job.

**Conseguenze.**
- Un aggiornamento di dbt può rompere la correzione: la versione è bloccata e la CI lo segnala.
- L'uso quotidiano ha un costo costante. Il ricalcolo completo invece si allunga di circa 10 secondi per ogni giorno di anagrafica: oltre 60–70 giorni non sta più nei 15 minuti e va velocizzato.
- Il progetto AWS ammette 10 esecuzioni contemporanee in tutto, quindi non si può riservarne una sola alla funzione.
- Il piano gratuito AWS termina il 23 giugno 2027: prima di allora si passa al piano a pagamento o si torna al percorso solo GitHub.
