# ADR-001: DuckDB in locale, MotherDuck per la condivisione

**Stato:** accettata; la parte MotherDuck è configurata ma non provata.

**Contesto.** Budget sotto i 10 €/mese, pochi milioni di righe per trimestre, CI senza credenziali.

**Decisione.** DuckDB su file per sviluppo e CI. Il target dbt `motherduck` usa lo stesso SQL per pubblicare i mart.

**Alternativa scartata: Snowflake.** È la piattaforma che conosco meglio, ma la prova è a tempo e poi si paga il calcolo. Inoltre la CI avrebbe bisogno di un account.

**Conseguenze.**
- L'intera pipeline gira su un portatile: 8,57 milioni di prezzi, 124 nodi dbt in circa 17 secondi.
- Un solo processo può scrivere alla volta: il DAG ha `max_active_runs=1`.
- Il SQL usa funzioni DuckDB (`qualify`, liste, `group by all`): una migrazione richiede lavoro.
