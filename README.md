# TCO flotta aziendale

[English version](README.en.md)

Quanto costa davvero un'auto aziendale, per l'azienda e per chi la usa? Questo progetto costruisce la risposta **solo su dati pubblici**, con una pipeline ELT moderna: Python, DuckDB, dbt, Airflow.

**[Apri la pagina web](https://selectfromclaudio.github.io/TCO/)**: prezzi di oggi, calcolatore e query pronte, senza installare nulla.

[![Prezzi dei carburanti per regione nella pagina web](docs/immagini/pagina.png)](https://selectfromclaudio.github.io/TCO/)

## Stato

| Componente | Stato |
|---|---|
| Prezzi carburanti MIMIT | Dalla fonte al mart, su dati reali |
| Fringe benefit | Regole 2026 in seed con fonti citate, 18 casi verificati |
| Consumi e CO₂ delle auto | 2.319 versioni dalla guida CO₂ del MIMIT, edizione 2025. Sostituisce EEA finché la fonte è offline ([ADR-012](docs/decisions/ADR-012-guida-co2-come-riserva.md)) |
| Veicoli EEA | Codice pronto, provato su un campione sintetico. **Nessun dato reale** ([ADR-004](docs/decisions/ADR-004-eea-offline.md)) |
| Pagina web | Prezzi, calcolatore e query nel browser, aggiornata ogni giorno ([ADR-013](docs/decisions/ADR-013-pagina-web-pubblica.md)) |
| Job giornaliero su AWS | Lambda programmata, dati su S3, rilascio da GitHub senza chiavi ([ADR-014](docs/decisions/ADR-014-job-giornaliero-su-lambda.md)) |
| Chat sui dati | Attiva nella pagina; nelle prove 86% di risposte corrette ([ADR-015](docs/decisions/ADR-015-chat-della-pagina.md)) |
| TCO per scenario | Costo annuo per azienda e dipendente, anno 2026, auto a canone |

## Architettura

```mermaid
flowchart LR
    M[MIMIT<br/>prezzi e impianti] --> P[Python<br/>tco-ingest]
    E[EEA<br/>veicoli] -.offline.-> P
    P --> L0[L0 raw<br/>Parquet, locale o S3]
    L0 --> L1[L1 staging<br/>tipi, SCD2]
    L1 --> L2[L2 intermediate<br/>controlli]
    L2 --> SC[Quarantena SC_]
    S[Seed RF_<br/>norme, costi ACI, auto] --> L2
    L2 --> L3[L3 mart]
    L3 --> W[Pagina web<br/>GitHub Pages]
    L3 --> AI[Chat<br/>domande libere]
```

L1, L2 e L3 vivono in DuckDB e sono costruiti da dbt. I nomi seguono [standard_naming.md](standard_naming.md).

| Mart | Una riga per |
|---|---|
| `FT_PREZZO_CARBURANTE` | giorno, provincia, carburante, self/servito, tipo di impianto |
| `MT_PREZZO_CARBURANTE_REGIONE` | regione, carburante, self/servito, all'ultima data |
| `DM_REGIONE`, `DM_DATA` | regione; giorno |
| `MT_TCO_SCENARIO` | scenario dell'utente: costo annuo per l'azienda e per il dipendente |
| `DM_VEICOLO`, `MT_PROFILO_COSTO_VEICOLO` | auto con consumi e CO₂; costo del carburante per auto e regione |

## Dove gira cosa

Lo stesso codice gira in due posti indipendenti: nel cloud, per la pagina pubblica, e sul computer di chi lo installa.

```mermaid
flowchart TB
    M[MIMIT<br/>prezzi e impianti]
    subgraph AWS[AWS: raccolta e calcolo]
        SC[Scheduler<br/>ogni giorno alle 10:15] --> LA[Lambda<br/>tco-ingest e dbt]
        LA --> RAW[(S3 raw/<br/>file originali)]
        LA --> RIS[(S3 pagina/<br/>risultati)]
        RIS --> CH[Chat<br/>API, Lambda e modello AI]
    end
    subgraph GH[GitHub: codice, test e pubblicazione]
        R[Repository] -->|a ogni PR| CI[CI<br/>test]
        R -->|a ogni merge| J[Job Pagina<br/>ogni giorno dalle 9:37 UTC]
        J --> GP[GitHub Pages]
    end
    subgraph PC[Il tuo computer: uso personale]
        AF[Airflow o comandi<br/>tco-ingest e dbt] --> DB[(DuckDB<br/>locale)]
        CSV[I tuoi scenari] --> AF
        DB --> U[Query, TCO e pagina<br/>in locale]
    end
    M --> LA
    M --> AF
    J -->|aggiorna e avvia| LA
    RIS -->|dati pronti| J
    R -->|git clone| AF
    GP --> B[Browser di chi visita]
    B -.->|domanda libera| CH
```

| Dove | Che cosa fa | Quando |
|---|---|---|
| **AWS** | Scarica i prezzi dal MIMIT, conserva gli originali su S3, esegue dbt con i suoi test, salva i risultati | Ogni giorno alle 10:15 ora italiana, o quando lo chiede GitHub |
| **GitHub** | Conserva il codice e lo prova (CI). Aggiorna Lambda, controlla che nessun giorno sparisca, prova la pagina nel browser e la pubblica | CI a ogni PR e merge; pubblicazione ogni giorno e a ogni merge |
| **Browser di chi visita** | Esegue calcolatore e query con DuckDB. I valori inseriti nel calcolatore non lasciano il browser | All'uso |
| **Il tuo computer** | Tutta la pipeline con i tuoi scenari, senza account AWS o GitHub | Quando vuoi, o ogni giorno con Airflow |

Se AWS non è disponibile, il job Pagina può calcolare tutto su GitHub: si avvia a mano con `origine: github`. Dettagli in [ADR-014](docs/decisions/ADR-014-job-giornaliero-su-lambda.md).

### Che cosa puoi fare sul tuo computer

| Che cosa | Comando | Serve anche |
|---|---|---|
| Scaricare i prezzi del giorno o un trimestre | `uv run tco-ingest …` | |
| Costruire il database ed eseguire i test sui dati | `./scripts/build.sh` | |
| [Calcolare i tuoi scenari](#calcolare-uno-scenario), con retribuzione e canone reali | `uv run tco-ingest scenari …` | |
| Esplorare tutte le tabelle, anche scrivendo SQL | `./scripts/vista.sh` | |
| [Aprire la pagina con i tuoi dati](#pagina-web) | `./scripts/pagina.sh` | |
| [Automatizzare la raccolta](#airflow-sul-proprio-computer) | `./scripts/airflow.sh` | Computer acceso |
| [Tenere i dati grezzi su S3](#s3-e-terraform-a-mano) | `./scripts/con_aws.sh …` | Un account AWS |

- I dati restano nella cartella `data/`, che git ignora. Senza `TCO_DATI` su S3 nulla arriva ad AWS, e in nessun caso alla pagina pubblica.
- Database locale e pagina pubblica non si sincronizzano: possono contenere giorni diversi.
- Gli scenari si salvano e si calcolano in blocco solo in locale. Nella pagina c'è il calcolatore, che non salva nulla.

## Come si esegue

Linux o macOS; su Windows serve WSL2. Servono git e [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/SelectFromClaudio/TCO.git
```

```bash
cd TCO
```

```bash
uv sync
uv run tco-ingest mimit-daily
./scripts/build.sh
```

Per caricare anche un trimestre di storia, prima di `build.sh`:

```bash
uv run tco-ingest mimit-archive --year 2026 --quarter 3 --name prezzo_alle_8
uv run tco-ingest mimit-archive --year 2026 --quarter 3 --name anagrafica_impianti_attivi --edges-only
```

Per esplorare i dati: [guida alle query](docs/guida-query.md). Le descrizioni di tabelle e colonne sono salvate nel database.

## Calcolare uno scenario

Copia [esempi/scenari.csv](esempi/scenari.csv) (valori **inventati**) nella cartella `data/`, che git ignora, e inserisci i tuoi. Poi:

```bash
uv run tco-ingest scenari --file data/scenari.csv
./scripts/build.sh
```

- Se usi Airflow, al posto di `build.sh` premi ▶ su `L1_L3_TCO`.
- Modifica il file con un editor di testo: i fogli di calcolo possono cambiare il formato delle date.
- I chilometri privati contano solo se il dipendente paga il proprio carburante: il fringe benefit usa una percorrenza convenzionale.
- Il risultato è in `l3.MT_TCO_SCENARIO`; gli scenari non utilizzabili sono in `l2.SC_ODS_UTENTE_SCENARIO`, con il motivo.
- Importi annui. Canone e altri costi senza IVA, prezzi dell'energia con IVA. Se manca il prezzo del carburante si usa la media regionale MIMIT.
- `PC_CONTRIBUTO_DATORE_MASSIMALE` è l'aliquota del datore che si ferma al massimale INPS, `PC_CONTRIBUTO_DATORE_ALTRO` quella che continua oltre.
- Costo ACI: scrivi il codice del modello in `EK_ACI_MODELLO` ([come trovarlo](docs/guida-query.md#codice-aci-di-un-modello)) oppure il valore in `IM_COSTO_ACI_EUR_KM`, che ha la precedenza.
- Consumo e CO₂: scrivi il codice dell'auto in `CD_VEICOLO` ([come trovarlo](docs/guida-query.md#codice-di-unauto)) e lascia vuoti alimentazione, carburante, consumo e CO₂; oppure scrivili tu, e avranno la precedenza.
- Per correggere uno scenario, ricaricalo con lo stesso codice. L0 è append-only: uno scenario tolto dal file resta nel mart.
- Non inserire nomi: la retribuzione è un dato personale se riconducibile a qualcuno. Con `TCO_DATI` su S3, il file finisce nel bucket.

## Test e lint

```bash
uv run pytest
uv run ruff check .
DBT_PROFILES_DIR="$PWD/dbt" TCO_DUCKDB="$PWD/data/tco.duckdb" uv run sqlfluff lint dbt/models dbt/tests dbt/snapshots
```

Confronto della mappa delle province con l'elenco ISTAT di oggi (serve la rete, quindi non è in CI):

```bash
uv run python scripts/confronto_province.py
```

Norme, costi ACI, consumi delle auto, province e carburanti stanno nelle tabelle `RF_`, che si aggiornano a mano: [come fare](docs/aggiornamento-rf.md).

Aggiornamento annuale dei costi ACI, con l'indirizzo dello zip preso dalla [pagina Open Data](https://aci.gov.it/attivita-e-progetti/studi-e-ricerche/open-data/):

```bash
uv run python scripts/aggiorna_costi_aci.py 2026 https://aci.gov.it//app/uploads/2026/09/FringeBenefit_2026_Ods.zip
```

Per esplorare i risultati nel browser ([guida alle query](docs/guida-query.md)):

```bash
./scripts/vista.sh
```

## Pagina web

Per provarla con i tuoi dati, scenari esclusi, dopo `build.sh`:

```bash
./scripts/pagina.sh
```

Si apre su http://localhost:8090. Quella pubblica si aggiorna da sola una volta al giorno e a ogni merge: AWS Lambda prepara i dati, GitHub Actions li prova e pubblica. Test nel browser, con Chrome installato:

```bash
uv run --group pagina python tests/pagina.py data/pagina
```

**Spegnere la chat.** Su GitHub: *Actions* → *Chat* → *Run workflow* → `spegni`; `accendi` la riattiva. La pagina resta online. Un'e-mail avvisa se arrivano più di 100 richieste in 5 minuti.

## Airflow sul proprio computer

Facoltativo e indipendente dal job su AWS: aggiorna solo i dati del tuo computer.

Linux o macOS; su Windows serve WSL2. Sui Mac Intel tre librerie restano a versioni precedenti, le ultime già compilate: tra queste `cryptography` 48, con vulnerabilità note corrette solo dopo. Non esporre Airflow in rete: lo script fa rispondere la pagina web solo al tuo computer. Interfaccia su http://localhost:8080, con utente e password in `.airflow/simple_auth_manager_passwords.json.generated`.

```bash
./scripts/airflow.sh
```

| DAG | Quando | Cosa fa |
|---|---|---|
| `L0_MIMIT` | ogni giorno alle 9:10 | Estrae prezzi e anagrafica; riprova per tre ore se la fonte è in ritardo |
| `L0_MIMIT_ARCHIVIO` | ogni lunedì, o a mano con anno e trimestre | Carica l'ultimo trimestre chiuso; saltato se non è pubblicato |
| `L0_T_EEA_VEICOLO` | a mano | Estrae le immatricolazioni EEA |
| `L1_L3_TCO` | quando L0 MIMIT è aggiornato | Seed, snapshot, L1, L2, L3, ognuno con i suoi test |

Su Mac, con il Python di python.org, installa prima i certificati: senza, l'installazione si ferma con `CERTIFICATE_VERIFY_FAILED`.

```bash
"/Applications/Python 3.12/Install Certificates.command"
```

I DAG nascono in pausa: attivali dall'interfaccia. Un caricamento MIMIT aspetta la fine della build in corso, e viceversa. Dopo un errore, *Clear* sul task fallito riprende da quel passo. Chiudi le altre connessioni al database: DuckDB accetta un solo scrittore.

Per ricevere un avviso quando un task fallisce, imposta `TCO_WEBHOOK_AVVISI` con un webhook in formato Slack prima di avviare Airflow. L'indirizzo è un segreto: non va nel repo.

Con L0 su S3 Airflow usa un ruolo che vede solo `raw/` (output `ruolo_pipeline` di Terraform). Si configura una volta:

```bash
aws configure set role_arn ARN-DEL-RUOLO --profile tco-pipeline
```

```bash
aws configure set source_profile tco --profile tco-pipeline
```

```bash
aws configure set region eu-north-1 --profile tco-pipeline
```

Poi, circa ogni tre mesi, `aws login --profile tco`. Avvio:

```bash
TCO_DATI=s3://NOME-BUCKET ./scripts/airflow.sh
```

## S3 e Terraform a mano

Con L0 su S3 (serve un profilo della AWS CLI, predefinito `tco`):

```bash
export TCO_DATI=s3://NOME-BUCKET DBT_TARGET=s3
./scripts/con_aws.sh uv run tco-ingest mimit-daily
./scripts/con_aws.sh ./scripts/build.sh
```

Terraform, dalla cartella `infra/terraform/` (variabili in un file `.tfvars` non versionato). `con_aws.sh` serve anche qui, perché il backend S3 non legge i profili di `aws login`:

```bash
../../scripts/con_aws.sh terraform init -backend-config=bucket=NOME-BUCKET
../../scripts/con_aws.sh terraform plan
```

La prima volta serve un'immagine prima della funzione. Si crea l'archivio, si carica l'immagine con il tag `iniziale`, poi si applica il resto:

```bash
../../scripts/con_aws.sh terraform apply -target=aws_ecr_repository.lambda
```

```bash
docker build --provenance=false --platform linux/amd64 -f infra/lambda/Dockerfile -t ARCHIVIO:iniziale .
```

```bash
aws ecr get-login-password --region eu-north-1 --profile tco | docker login --username AWS --password-stdin REGISTRO
```

```bash
docker push ARCHIVIO:iniziale
```

```bash
../../scripts/con_aws.sh terraform apply
```

`ARCHIVIO` è l'output `archivio_immagini`, `REGISTRO` la sua parte prima della barra. `docker build` va eseguito dalla cartella principale del progetto. Da qui in poi le immagini le carica GitHub, a ogni merge.

Su GitHub servono due *secrets*: `AWS_RUOLO` (output `ruolo_github`) e `TCO_BUCKET` (nome del bucket). Senza, il job calcola tutto su GitHub.

Per la chat, prima di `terraform apply` si crea il codice iniziale; poi lo aggiorna GitHub. L'output `chat` va nella *variable* `TCO_CHAT` su GitHub: senza, la pagina non ha la chat.

```bash
uv run python scripts/pacchetto_chat.py build/chat.zip
```

Variabili d'ambiente: `TCO_DATI` (cartella o `s3://...`; se locale, percorso assoluto), `TCO_DUCKDB` (file del database), `DBT_TARGET`, `MOTHERDUCK_TOKEN`, `TCO_AWS_PROFILE` (profilo usato da `con_aws.sh`), `TCO_WEBHOOK_AVVISI`.

## Qualità dei dati

- 8.663.908 prezzi reali caricati (1 luglio – 30 settembre 2026, 22 e 23 dicembre 2026); lo 0,7% è in quarantena con il motivo.
- Scenari di TCO: 21 casi inventati ricalcolati da uno script Python indipendente, 294 valori uguali al centesimo a ogni CI.
- Guida CO₂: 2.347 auto lette dal PDF, 28 in quarantena per errori della fonte o alimentazioni non gestite.
- Righe in ingresso = righe valide + quarantena, verificato a ogni build. Oltre il 2% di scarti in un giorno il build fallisce.
- Confronto con le medie regionali pubblicate dal MIMIT il 23 dicembre 2026: 74 valori confrontati, scarto massimo 0,4 centesimi per benzina e gasolio, 1,4 per il metano. Restano fuori Trento e Bolzano, per un nome diverso nella pagina.

## Decisioni

1. [DuckDB e MotherDuck](docs/decisions/ADR-001-duckdb-e-motherduck.md)
2. [Airflow in un ambiente separato](docs/decisions/ADR-002-airflow.md)
3. [L0 grezzo e SCD2](docs/decisions/ADR-003-l0-grezzo-e-scd2.md)
4. [EEA offline](docs/decisions/ADR-004-eea-offline.md)
5. [Regole fiscali nei seed](docs/decisions/ADR-005-regole-fiscali-nei-seed.md)
6. [Costo ACI come input](docs/decisions/ADR-006-costo-aci-come-input.md) (sostituita dalla 10)
7. [L0 su S3](docs/decisions/ADR-007-l0-su-s3.md)
8. [Scenari di TCO](docs/decisions/ADR-008-scenari-tco.md)
9. [Licenze e dati pubblici senza licenza](docs/decisions/ADR-009-licenze-e-open-data-by-default.md)
10. [Costo ACI dal codice del modello](docs/decisions/ADR-010-costo-aci-dal-codice.md)
11. [DAG collegati dagli asset e ruolo AWS](docs/decisions/ADR-011-dag-per-asset-e-ruolo-dedicato.md)
12. [Guida CO₂ come riserva di EEA](docs/decisions/ADR-012-guida-co2-come-riserva.md)
13. [Pagina web con DuckDB nel browser](docs/decisions/ADR-013-pagina-web-pubblica.md)
14. [Job giornaliero su AWS Lambda](docs/decisions/ADR-014-job-giornaliero-su-lambda.md)
15. [Chat della pagina](docs/decisions/ADR-015-chat-della-pagina.md)
16. [Consumi reali](docs/decisions/ADR-016-consumi-reali.md)

Fonti e licenze: [docs/sources.md](docs/sources.md).

## Limiti noti

- Pagina web: calcolatore e query scaricano circa 10 MB e richiedono un browser recente. Provata con Chromium; Safari e Firefox non ancora.
- Storia dei prezzi con un buco da ottobre al 21 dicembre 2026: l'archivio del quarto trimestre non è ancora pubblicato. Quando esce, lo caricheranno il job giornaliero e, in locale, `L0_MIMIT_ARCHIVIO`.
- MotherDuck non è provato. Airflow è provato su Linux e su un Mac Intel con dati locali, con S3 solo su Linux; gira solo quando il computer è acceso.
- Lambda: il ricalcolo completo con un trimestre usa quasi tutta la memoria disponibile (3 GB). Se non bastasse, resta `origine: github`.
- Le province seguono le sigle del MIMIT, precedenti alla riforma sarda del 2026: i risultati per regione sono corretti, quelli per provincia in Sardegna non corrispondono ai confini attuali.
- Consumi ed emissioni sono valori di omologazione, di solito più bassi di quelli reali.
- TCO: solo anno intero, auto a canone, periodo d'imposta 2026, reddito oltre 15.000 euro. Esclusi addizionali, IRAP, TFR, carichi di famiglia. Non è consulenza fiscale.
- Acquisto non calcolato: senza valore residuo il costo sarebbe fuorviante.
- Fuori ambito per scelta: valori residui, stima dei canoni, classifiche di convenienza.

## Prossimi passi

1. Caricare EEA quando la fonte torna disponibile, confrontarla con la guida MIMIT e renderla fonte principale.
2. Anno 2027 per `MT_TCO_SCENARIO`: costi ACI e regole fiscali, dopo la pubblicazione della legge di bilancio.
3. Energia elettrica: dataset ARERA; ricarica pubblica come input finché i dati PUN non sono scaricabili.
4. Bollo auto per regione.
5. Consumi reali accanto a quelli dichiarati, quando EEA torna disponibile ([ADR-016](docs/decisions/ADR-016-consumi-reali.md)).
6. v2: immatricolazioni ACEA e UNRAE, dopo verifica delle licenze.
