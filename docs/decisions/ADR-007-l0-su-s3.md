# ADR-007: L0 su S3 con un bucket esistente

**Stato:** accettata.

**Contesto.** Il bucket nella regione del progetto AWS (`eu-north-1`) è stato creato a mano: vuoto, privato e cifrato (SSE-S3).

**Decisione.**
- Terraform legge il bucket come `data` e non lo gestisce: un `destroy` non può cancellarlo.
- Su S3 va solo L0. DuckDB resta un file locale, ricostruibile da L0.
- `scripts/con_aws.sh` passa le credenziali temporanee del profilo al solo processo figlio. Niente chiavi in file o nel repo.
- Su S3 la scrittura è diretta: un oggetto compare solo quando è completo. La policy della pipeline può quindi fare a meno di `s3:DeleteObject`.

**Verifica (24 dicembre 2026).** 97 file, 114 MB. `dbt build` da S3: 124 controlli superati. Le tabelle L2 e L3 coincidono riga per riga con quelle costruite dai file locali, esclusa `TS_CARICAMENTO`.

**Conseguenze.** Il nome del bucket contiene l'ID del progetto AWS: si passa come variabile e non si scrive nel repo. Le credenziali scadono, quindi per un'esecuzione pianificata servirà un ruolo dedicato. Il DAG Airflow non è ancora stato provato con S3.
