# ADR-002: Airflow in un ambiente separato

**Stato:** accettata. La struttura dei DAG è in [ADR-011](ADR-011-dag-per-asset-e-ruolo-dedicato.md).

**Decisione.** Airflow 3 orchestra i job, con un proprio progetto uv in `airflow/`. I task lanciano i comandi del progetto principale.

**Perché separato.** Airflow e dbt fissano versioni diverse delle stesse librerie. Due lockfile evitano il conflitto e mantengono la pipeline eseguibile senza orchestratore.

**Alternativa scartata: GitHub Actions pianificata.** Costa zero e basterebbe per un job al giorno, ma non offre retry per task, backfill e storia delle esecuzioni.

**Conseguenze.** Serve una macchina accesa: un Airflow gestito supera il budget. Il DAG non ha `catchup`, perché l'URL giornaliero serve solo l'ultimo file: i giorni persi si recuperano dall'archivio trimestrale.
