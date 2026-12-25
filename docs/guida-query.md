# Guida alle query

Il database è un file DuckDB: niente server, utente o password. Si crea con i comandi del [README](../README.md#come-si-esegue).

```bash
duckdb -readonly data/tco.duckdb
```

Le stesse query, scenari esclusi, si provano senza installare nulla nella [pagina web](https://selectfromclaudio.github.io/TCO/#query).

Per esplorare i dati nel browser, su qualsiasi sistema:

```bash
./scripts/vista.sh
```

Lo script copia il database in `data/vista.duckdb` e apre la copia nell'interfaccia di DuckDB, che richiede internet. Per chiudere scrivi `.quit` nel Terminale. Per vedere i dati nuovi chiudi e rilancia lo script: la copia si rifà da zero, quindi non salvarci nulla.

Con DBeaver o DataGrip la stringa è `jdbc:duckdb:/percorso/TCO/data/tco.duckdb`, ma il driver 2.0.1 non supporta i Mac Intel: lì usa `vista.sh`. Chiudi ogni connessione a `tco.duckdb` prima di una build: blocca il file. La copia aperta da `vista.sh` invece non dà problemi.

## Da dove partire

| Schema | Contenuto |
|---|---|
| `l3` | Risultati: parti da qui |
| `rf` | Regole fiscali e classificazioni |
| `l2` | Passaggi intermedi e scarti (`SC_`) |
| `l1` | Dati di origine tipizzati |

## Che cosa contiene una tabella

Le descrizioni sono nel database, anche in DBeaver.

```sql
select schema_name, table_name, comment
from (
    select schema_name, table_name, comment from duckdb_tables()
    union all
    select schema_name, view_name, comment from duckdb_views() where not internal
)
order by schema_name, table_name;
```

```sql
select column_name, data_type, comment
from duckdb_columns()
where table_name = 'FT_PREZZO_CARBURANTE'
order by column_index;
```

## Prezzi

Benzina self per regione, all'ultima rilevazione:

```sql
select DE_REGIONE, IM_PREZZO_MEDIO_EUR, NR_PREZZO_N, DT_RILEVAZIONE
from l3.MT_PREZZO_CARBURANTE_REGIONE
where CD_CARBURANTE = 'BENZINA' and FL_SELF
order by IM_PREZZO_MEDIO_EUR;
```

Andamento mensile. La media si calcola da somma e conteggio, mai come media di medie:

```sql
select
    d.NR_ANNO,
    d.NR_MESE,
    f.CD_CARBURANTE,
    round(sum(f.IM_PREZZO_SOMMA_EUR) / sum(f.NR_PREZZO_N), 3) as IM_PREZZO_MEDIO_EUR
from l3.FT_PREZZO_CARBURANTE as f
inner join l3.DM_DATA as d on f.FK_DATA = d.ID_DATA
where f.CD_CARBURANTE in ('BENZINA', 'GASOLIO') and f.FL_SELF and f.CD_TIPO_IMPIANTO = 'STRADALE'
group by all
order by all;
```

## Codice ACI di un modello

Il codice va nella colonna `EK_ACI_MODELLO` dello scenario. Cambia `PANDA` con il tuo modello e controlla l'alimentazione.

```sql
select EK_ACI_MODELLO, DE_MARCA, DE_MODELLO, DE_ALIMENTAZIONE, IM_COSTO_ACI_EUR_KM
from rf.RF_COSTO_ACI
where DE_MODELLO ilike '%PANDA%' and year(DT_VALIDITA_DA) = 2026
order by DE_MODELLO;
```

## Codice di un'auto

Il codice va nella colonna `CD_VEICOLO` dello scenario e riempie alimentazione, carburante, consumo e CO₂ lasciati vuoti. Cambia `GRANDE PANDA` con il tuo modello.

```sql
select CD_VEICOLO, DE_MARCA, DE_MODELLO, CD_ALIMENTAZIONE, CD_CARBURANTE,
    NR_CONSUMO_L100KM, NR_CONSUMO_KWH100KM, NR_EMISSIONE_CO2_GKM
from l3.DM_VEICOLO
where DE_MARCA || ' ' || DE_MODELLO ilike '%GRANDE PANDA%'
order by DE_MODELLO;
```

I valori sono quelli massimi dichiarati dal costruttore; i minimi sono nelle colonne `MINIMO` e `MINIMA`. Se l'auto non c'è, può essere uscita dopo l'edizione della guida o avere valori sbagliati nella fonte:

```sql
select CD_VEICOLO, DE_MARCA, DE_MODELLO, DE_MOTIVO_SCARTO
from l2.SC_RF_VEICOLO_MIMIT
order by CD_VEICOLO;
```

## Scarti

```sql
select DE_MOTIVO_SCARTO, count(*) as NR_SCARTO_N
from l2.SC_ODS_MIMIT_PREZZO_CARBURANTE
group by DE_MOTIVO_SCARTO
order by NR_SCARTO_N desc;
```

## Scenari di TCO

Le tabelle esistono solo dopo aver caricato almeno uno scenario.

```sql
select CD_SCENARIO, IM_COSTO_AZIENDA_EUR, IM_COSTO_AZIENDA_NETTO_EUR, IM_COSTO_DIPENDENTE_TOTALE_EUR, DE_MOTIVO_ESCLUSIONE
from l3.MT_TCO_SCENARIO
order by CD_SCENARIO;
```

`IM_COSTO_DIPENDENTE_TOTALE_EUR` somma il netto perso (`IM_COSTO_DIPENDENTE_EUR`) e l'energia dei chilometri privati, se la paga il dipendente (`IM_ENERGIA_DIPENDENTE_EUR`).

Se uno scenario manca, è stato scartato:

```sql
select CD_SCENARIO, DE_MOTIVO_SCARTO
from l2.SC_ODS_UTENTE_SCENARIO;
```

## Attenzione a

- **Unità diverse:** METANO, GNL e LGNC sono al chilo, gli altri al litro (`CD_UNITA_MISURA`).
- **Self e servito:** filtra sempre `FL_SELF`, o mescoli due prezzi diversi.
- **Province sarde:** seguono i confini precedenti al 2026.
