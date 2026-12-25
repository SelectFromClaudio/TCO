# Standard di naming
 
Regole vincolanti per tabelle, colonne e job. Ogni caso non previsto va segnalato e risolto aggiornando questo file. Non si inventano prefissi o convenzioni nuove.
 
## Regole generali
- **Lingua:** nomi di tabelle e colonne in **italiano**.
- **Forma:** `MAIUSCOLO_CON_UNDERSCORE`. Niente spazi, accenti, caratteri speciali o nomi tra virgolette.
- **Entità al singolare:** `VEICOLO`, non `VEICOLI`.
- **Abbreviazioni:** si usano solo quelle elencate in fondo al file. Altrimenti la parola va scritta per intero.
 
## Layer
 
| Layer | Contenuto | Corrispondenza dbt |
|---|---|---|
| **L0** | Dati come estratti da ogni run del job, append-only, senza trasformazioni | `sources` (+ caricamento Python) |
| **L1** | Dati storicizzati (SCD2) o in full refresh, con colonne rinominate secondo questo standard e tipizzate | `snapshots` + `models/staging` |
| **L2** | Trasformazioni e regole di business sui record validi di L1 | `models/intermediate` |
| **L3** | Mart modellati, in sola lettura, esposti a consultazione e bot AI | `models/marts` |
 
**Zone di storage:** `raw` contiene L0 in Parquet, partizionato per `DT_ESTRAZIONE`. L1 corrisponde a staging, L2 e L3 a curated.

**Storico SCD2:** lo snapshot dbt prende il suffisso `_STORICO` (`ODS_MIMIT_IMPIANTO_STORICO`) e usa timestamp tecnici. La vista L1 senza suffisso espone `DT_VALIDITA_DA`, `DT_VALIDITA_A` (esclusa) e `FL_CORRENTE`, ed è l'unica da usare a valle.

**Validità delle `RF_`:** `DT_VALIDITA_A` è **inclusa** e sempre compilata. Una norma senza scadenza ha `9999-12-31`; una sostituita finisce il giorno prima dell'inizio della successiva; un valore annuale o da riverificare finisce con il periodo verificato. `FL_CORRENTE` non serve. Vedi [docs/aggiornamento-rf.md](docs/aggiornamento-rf.md).

**Record non validi:** i record che non superano i controlli di qualità tra L1 e L2 finiscono nella tabella di quarantena `SC_<NOME_TABELLA>`, con la colonna `DE_MOTIVO_SCARTO`. Non bloccano il caricamento, salvo che superino una soglia definita nei test dbt.
 
## Prefissi delle tabelle
 
| Layer | Prefisso | Schema del nome | Esempio |
|---|---|---|---|
| L0 | `T_` | `T_<SORGENTE>_<ENTITÀ>` | `T_EEA_VEICOLO` |
| L1 | `ODS_` | `ODS_<SORGENTE>_<ENTITÀ>` | `ODS_MIMIT_PREZZO_CARBURANTE` |
| L2 | `WK_` | `WK_<ENTITÀ>[_<QUALIFICATORE>]` | `WK_PREZZO_CARBURANTE_GIORNO` |
| L2 | `SC_` | `SC_<NOME_TABELLA_DI_ORIGINE>` | `SC_ODS_EEA_VEICOLO` |
| L3 | `FT_` | tabella dei fatti | `FT_PREZZO_CARBURANTE` |
| L3 | `DM_` | dimensione | `DM_VEICOLO` |
| L3 | `BR_` | tabella bridge o di relazione | `BR_VEICOLO_ALIMENTAZIONE` |
| L3 | `MT_` | mart aggregato o di scenario | `MT_TCO_SCENARIO` |
| seed | `RF_` | tabella di riferimento statica o normativa | `RF_REGOLA_FRINGE_BENEFIT` |
 
Il prefisso **non dipende dal modo in cui la tabella è materializzata** (vista o tabella fisica). Quello si decide nella configurazione dbt.
 
## Prefissi delle colonne (da L1 in poi)
 
| Prefisso | Significato | Esempio |
|---|---|---|
| `ID_` | Chiave surrogata primaria della tabella | `ID_VEICOLO` |
| `FK_` | Chiave surrogata che punta a un'altra tabella; stesso nome dopo il prefisso della `ID_` a cui punta | `FK_VEICOLO` |
| `EK_` | Chiave naturale o esterna, come arriva dalla sorgente | `EK_EEA_VEICOLO` |
| `CD_` | Codice che non è chiave | `CD_ALIMENTAZIONE` |
| `DE_` | Descrizione o testo | `DE_MARCA` |
| `NR_` | Quantità numerica non monetaria | `NR_CONSUMO_L100KM` |
| `IM_` | Importo monetario | `IM_PREZZO_EUR_L` |
| `PC_` | Percentuale, salvata come numero da 0 a 100 | `PC_FRINGE_BENEFIT` |
| `DT_` | Data | `DT_RILEVAZIONE` |
| `TS_` | Timestamp | `TS_CARICAMENTO` |
| `FL_` | Flag booleano | `FL_ELETTRICA` |
 
**Unità di misura:** è un suffisso obbligatorio per le colonne `NR_` e `IM_`, e si usano solo le unità elencate in fondo al file. Quando l'unità varia per riga, il nome si ferma a `EUR` e la colonna `CD_UNITA_MISURA` la specifica (prezzi dei carburanti: `EUR_L` o `EUR_KG`). Coordinate, anni, mesi, decimali, fattori, priorità, numeri di riga e di pagina non hanno unità.

**Valori minimi e massimi:** se la fonte dà un intervallo, la colonna senza qualificatore contiene il massimo e quella con `MINIMO` o `MINIMA` prima dell'unità il minimo, per esempio `NR_CONSUMO_MINIMO_L100KM`.

**Codici creati dal progetto:** se la fonte non ha una chiave, il codice assegnato prende `CD_`, non `EK_`, per esempio `CD_VEICOLO`.
 
## Colonne tecniche obbligatorie
 
| Colonna | Layer | Contenuto |
|---|---|---|
| `TS_CARICAMENTO` | tutti | Momento del caricamento |
| `CD_SORGENTE` | L0, L1 | Sorgente di provenienza |
| `CD_RUN` | L0 | Identificativo della run di estrazione |
| `CD_HASH_RECORD` | L1 | Hash degli attributi, per rilevare le variazioni |
| `DT_VALIDITA_DA`, `DT_VALIDITA_A` | L1 storicizzate (SCD2), `RF_` versionate | Periodo di validità del record; la fine è esclusa in L1, inclusa nelle `RF_` |
| `FL_CORRENTE` | L1 storicizzate (SCD2) | Vero per la versione corrente |
 
## Job
Schema del nome: `<LAYER>_<NOME_TABELLA_PRODOTTA>`, per esempio `L0_T_EEA_VEICOLO` e `L1_ODS_EEA_VEICOLO`. Un job produce una sola tabella. Se ne produce di più, si usa il nome del gruppo di asset dell'orchestratore, per esempio `L0_MIMIT`.

Casi risolti:
- **Job che alimenta le stesse tabelle da un'altra origine:** nome del gruppo più l'origine, per esempio `L0_MIMIT_ARCHIVIO`.
- **Job che attraversa più layer:** primo e ultimo layer più il nome del progetto, per esempio `L1_L3_TCO`. I suoi task portano il nome del passo: `RF`, `SNAPSHOT`, `L1`, `L2`, `L3`.
 
## Abbreviazioni ammesse
- **Sorgenti:** `EEA`, `EEA_CAMPIONE` (solo test, dati sintetici), `UTENTE` (scenari forniti in CSV), `ACI`, `MIMIT`, `ARERA`, `PUN`, `ACEA`, `UNRAE`, `ISTAT`
- **Unità di misura:** `EUR`, `KM`, `L`, `KWH`, `KW`, `GKM` (g/km), `L100KM`, `KWH100KM`, `KG100KM`, `EUR_L`, `EUR_KWH`, `EUR_KM`, `EUR_KG`, `KG`, `CM3`, `N` (conteggio)
- **Termini:** `TCO`, `CO2`, `URL`, `IRPEF`, `IRES`, `IVA`, `RAL`
 
Per aggiungere un'abbreviazione si aggiorna questo file, nella stessa modifica che la introduce.
 