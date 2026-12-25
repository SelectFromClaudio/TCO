# Aggiornare le tabelle RF

Le tabelle `RF_` contengono norme, costi ACI, consumi delle auto, province e carburanti. Ognuna è un CSV in `dbt/seeds/`. **Non si aggiornano da sole dalle fonti:** una regola fiscale va letta da una persona sulla fonte ufficiale. Il passo `RF` della build ricarica i CSV a ogni esecuzione, quindi basta modificare il file.

## Cosa controllare e quando

| Tabella | Quando | Fonte | Come |
|---|---|---|---|
| `RF_COSTO_ACI` | Ogni anno, quando ACI pubblica i nuovi file | [Open Data ACI](https://aci.gov.it/attivita-e-progetti/studi-e-ricerche/open-data/) | Script |
| `RF_VEICOLO_MIMIT` | Ogni anno, quando esce la nuova edizione | Guida CO₂ del MIMIT | Script |
| `RF_SCAGLIONE_IRPEF`, `RF_DETRAZIONE_LAVORO`, `RF_CUNEO_FISCALE`, `RF_REGOLA_AUTO_AZIENDA` | Ogni anno, dopo la legge di bilancio | [Normattiva](https://www.normattiva.it/) | A mano |
| `RF_SOGLIA_CONTRIBUTIVA` | Ogni anno, dopo la circolare INPS sui minimali e massimali | [INPS](https://www.inps.it/) | A mano |
| `RF_SOGLIA_FRINGE_BENEFIT` | Prima del 2028, o se cambia la norma | Normattiva | A mano |
| `RF_REGIME_FRINGE_BENEFIT`, `RF_REGOLA_FRINGE_BENEFIT` | Ogni anno: senza scadenza, non segnalano da sole un cambio di norma | Normattiva | A mano |
| `RF_PROVINCIA` | Se `scripts/confronto_province.py` trova differenze | [SITUAS](https://situas.istat.it/) (ISTAT) | A mano |
| `RF_CARBURANTE` | Se compaiono scarti `CARBURANTE_NON_CLASSIFICATO` | Descrizioni del MIMIT | A mano |

Gli articoli esatti sono nella colonna `DE_URL_FONTE` e in [sources.md](sources.md). `RF_PROVINCIA` e `RF_CARBURANTE` non hanno date di validità: lì si modifica la riga. Nemmeno `RF_VEICOLO_MIMIT`: conta l'edizione.

## Le date di validità

Si riferiscono al periodo d'imposta. Il calcolo usa la riga valida **il 31 dicembre** dell'anno dello scenario. La data di fine è inclusa e sempre compilata.

| Caso | `DT_VALIDITA_A` |
|---|---|
| Norma senza scadenza | `9999-12-31` |
| Norma sostituita | Il giorno prima dell'inizio della successiva |
| Valore annuale o da riverificare | Fine del periodo verificato, per esempio `2026-12-31`, anche senza una riga successiva |

**Non mettere `9999-12-31` a un valore che va ricontrollato ogni anno:** gli scenari dell'anno dopo userebbero i valori vecchi senza avvisare.

Un buco tra due periodi è ammesso: significa «non verificato» e il risultato resta vuoto.

## Quando due righe possono valere insieme

- **Fasce della stessa regola:** scaglioni di reddito, fasce di CO2, con o senza figli. Le fasce non devono toccare lo stesso valore.
- **Regime generale e transitorio** in `RF_REGIME_FRINGE_BENEFIT`: decide `NR_PRIORITA`, vince il numero più basso.

Ogni altra sovrapposizione è un errore e il test `validita_rf` ferma la build.

## Fasce dimenticate

Il test `fasce_complete` ferma la build se, in un periodo, manca una parte della regola:

| Problema | Esempio |
|---|---|
| `BUCO` | Manca uno scaglione intermedio |
| `INIZIO_MANCANTE` | Il primo scaglione IRPEF non parte da zero |
| `FINE_MANCANTE` | Manca l'ultima fascia, quella senza limite superiore |
| `GRUPPO_ASSENTE` | Non è stata ricopiata la detrazione `AUMENTO` |

Non vede tutto: la prima fascia di `RF_CUNEO_FISCALE` e della detrazione `BASE` parte da 15.000 euro per scelta. Se manca, gli scenari in quella fascia danno `REDDITO_NON_COPERTO`. In `RF_REGIME_FRINGE_BENEFIT` non segnala un'estremità mancante del regime transitorio. Non controlla nemmeno che i valori siano giusti: per questo servono i casi calcolati a mano.

Se una norma viene **abolita**, togli il suo gruppo da `sempre_presenti` in `dbt/seeds/_seeds.yml`. Se anche gli anni passati devono restare controllati, tieni il gruppo e aggiungi una riga con importi a zero.

## Aggiornare una norma

1. Leggi il testo in vigore sulla fonte ufficiale. Una proposta o un articolo di giornale non bastano.
2. **Non sovrascrivere la riga vecchia:** gli scenari degli anni passati la usano. Aggiungine una nuova con `DE_FONTE` e `DE_URL_FONTE`.
3. Se la riga vecchia ha `9999-12-31`, chiudila al giorno prima della nuova.
4. Se la regola è a fasce, riscrivi **tutte** le fasce per il nuovo periodo, anche quelle che non cambiano.
5. Aggiorna [sources.md](sources.md) con la data del controllo.
6. Aggiungi casi calcolati a mano in `dbt/tests/netto_casi_noti.sql` o `dbt/tests/fringe_benefit_casi_noti.sql`. `tests/confronto_tco.py` ripete di proposito le regole del 2026: va esteso al nuovo anno.

Se cambia il **modo** di calcolare, e non solo i valori, va modificata anche la macro in `dbt/macros/`.

Esempio con valori **inventati**: uno scaglione del 2026 e quello che lo sostituisce nel 2027.

```text
IM_REDDITO_OLTRE_EUR,IM_REDDITO_FINO_EUR,PC_IRPEF,DT_VALIDITA_DA,DT_VALIDITA_A,...
0,10000,10,2026-01-01,2026-12-31,...
0,12000,11,2027-01-01,2027-12-31,...
```

## Aggiornare i costi ACI

Con l'anno e l'indirizzo dello zip preso dalla pagina Open Data:

```bash
uv run python scripts/aggiorna_costi_aci.py 2027 INDIRIZZO_DELLO_ZIP
```

Gli altri anni restano. Se l'archivio non è come previsto lo script si ferma e non scrive nulla.

## Aggiornare la guida CO₂

Con l'anno dell'edizione e l'indirizzo del PDF:

```bash
uv run --group guida python scripts/aggiorna_guida_co2.py 2025 https://www.mimit.gov.it/images/stories/normativa/allegati/Guida_CO2_ed_2025.pdf
```

Il catalogo usa l'edizione più recente; le altre restano per gli scenari che ne citano i codici. Lo script si ferma se una tabella non è come previsto. Prima della PR:

- confronta qualche pagina del PDF con il seed;
- guarda gli scarti in `l2.SC_RF_VEICOLO_MIMIT`: oltre il 2% la build si ferma, di solito perché il PDF è stato letto male.

**Non correggere a mano i valori sbagliati nella guida:** restano in quarantena e nello scenario si scrivono i valori giusti.

## Provare e pubblicare

Quando nessun DAG è in esecuzione:

```bash
./scripts/build.sh rf
```

Controlla i CSV e le date. Poi la build completa, che ricalcola anche i casi noti:

```bash
./scripts/build.sh
```

Infine PR, CI verde e merge. Sul computer con Airflow basta `git pull`: la build successiva usa i nuovi valori.

La pagina web si aggiorna da sola al merge. Solo se cambiano `RF_PROVINCIA` o `RF_CARBURANTE` rilancia il workflow *Pagina* con `da_zero`, dopo aver letto i limiti nell'[ADR-013](decisions/ADR-013-pagina-web-pubblica.md).

## Come accorgersi che manca qualcosa

| Segnale | Causa |
|---|---|
| `REGOLE_ANNO_NON_CARICATE` in `MT_TCO_SCENARIO` | Manca l'anno in `RF_REGOLA_AUTO_AZIENDA` |
| `REDDITO_NON_COPERTO` in `MT_TCO_SCENARIO` | Reddito sotto il minimo coperto, oppure manca l'anno in una delle altre tabelle fiscali |
| `MODELLO_ACI_SCONOSCIUTO` in `SC_ODS_UTENTE_SCENARIO` | Codice assente in `RF_COSTO_ACI` per quell'anno |
| `VEICOLO_SCONOSCIUTO` in `SC_ODS_UTENTE_SCENARIO` | Codice assente in `RF_VEICOLO_MIMIT`, oppure auto in quarantena |
| `CARBURANTE_NON_CLASSIFICATO` in `SC_ODS_MIMIT_PREZZO_CARBURANTE` | Descrizione assente in `RF_CARBURANTE`. La build si ferma solo oltre il 2% di scarti |
| `PROVINCIA_NON_VALIDA` in `SC_ODS_MIMIT_PREZZO_CARBURANTE` | Sigla assente in `RF_PROVINCIA`, o errata nella fonte |
