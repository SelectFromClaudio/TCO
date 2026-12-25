Descrizioni delle colonne ripetute in più tabelle. Nei file YAML si richiamano con `doc('nome_colonna')`.

{% docs cd_alimentazione %}
ELETTRICA, PLUGIN o ALTRA: le categorie del fringe benefit.
{% enddocs %}

{% docs cd_carburante %}
Tipo di carburante, con i codici di RF_CARBURANTE. Null se il veicolo è elettrico o la descrizione non è classificata.
{% enddocs %}

{% docs cd_hash_record %}
Hash del contenuto della riga.
{% enddocs %}

{% docs cd_modalita_alimentazione %}
Codice EEA della modalità di alimentazione; P indica le plug-in.
{% enddocs %}

{% docs cd_paese %}
Paese di immatricolazione.
{% enddocs %}

{% docs cd_provincia %}
Sigla della provincia usata dal MIMIT. In Sardegna segue i confini precedenti al 2026.
{% enddocs %}

{% docs cd_regione %}
Regione o provincia autonoma, codice ISO 3166-2, per esempio IT-25.
{% enddocs %}

{% docs cd_run %}
Run di estrazione che ha portato la riga in L0.
{% enddocs %}

{% docs cd_scenario %}
Codice dello scenario, scelto dall'utente. Mai un nome di persona.
{% enddocs %}

{% docs cd_sorgente %}
Sorgente del dato: MIMIT, EEA, UTENTE oppure EEA_CAMPIONE, il campione inventato dei test.
{% enddocs %}

{% docs cd_tabella_origine %}
Tabella EEA da cui proviene la riga.
{% enddocs %}

{% docs cd_tipo_impianto %}
STRADALE o AUTOSTRADALE.
{% enddocs %}

{% docs cd_unita_misura %}
Unità del prezzo del carburante: EUR_L (al litro) o EUR_KG (al chilo). Non confrontare prezzi con unità diverse.
{% enddocs %}

{% docs de_alimentazione %}
Alimentazione come descritta dalla fonte: in minuscolo per EEA, in maiuscolo per la guida MIMIT.
{% enddocs %}

{% docs de_bandiera %}
Marchio del distributore.
{% enddocs %}

{% docs de_carburante %}
Descrizione del carburante come comunicata dal gestore.
{% enddocs %}

{% docs de_comune %}
Comune.
{% enddocs %}

{% docs de_impianto %}
Nome dell'impianto.
{% enddocs %}

{% docs de_marca %}
Marca.
{% enddocs %}

{% docs de_modello %}
Nome commerciale.
{% enddocs %}

{% docs de_motivo_scarto %}
Primo controllo non superato; null se la riga è valida.
{% enddocs %}

{% docs dt_concessione %}
Data di concessione dell'auto al dipendente.
{% enddocs %}

{% docs dt_estrazione %}
Giorno del caricamento del file.
{% enddocs %}

{% docs dt_ordine %}
Data dell'ordine dell'auto. Con la data di concessione determina il regime del fringe benefit.
{% enddocs %}

{% docs dt_prima_immatricolazione %}
Data di prima immatricolazione, usata per la maggiorazione di anzianità.
{% enddocs %}

{% docs dt_rilevazione %}
Giorno del prezzo: valori in vigore alle 8.
{% enddocs %}

{% docs ek_mimit_impianto %}
Identificativo dell'impianto nella sorgente MIMIT.
{% enddocs %}

{% docs fk_impianto %}
Versione dell'impianto valida in quel giorno: collegamento a ODS_MIMIT_IMPIANTO.
{% enddocs %}

{% docs fl_accessorio %}
Vero se l'auto ha accessori o allestimenti non valorizzati nelle tabelle ACI e non comprati dal
dipendente: il fringe benefit aumenta della percentuale in `RF_REGOLA_FRINGE_BENEFIT`.
{% enddocs %}

{% docs fl_carburante_privato_azienda %}
Vero se l'azienda paga anche l'energia dei chilometri privati.
{% enddocs %}

{% docs fl_figlio_carico %}
Vero se il dipendente ha figli fiscalmente a carico: la soglia di esenzione è più alta.
{% enddocs %}

{% docs fl_formato_valido %}
Vero se la riga sorgente ha il numero di campi atteso.
{% enddocs %}

{% docs fl_massimale %}
Vero se al dipendente si applica il massimale contributivo INPS: di norma, chi non ha contributi
prima del 1996.
{% enddocs %}

{% docs fl_self %}
Vero per il self service, falso per il servito.
{% enddocs %}

{% docs fl_valore_illeggibile %}
Vero se almeno un campo scritto non è interpretabile.
{% enddocs %}

{% docs id_impianto %}
Chiave surrogata della versione dell'impianto.
{% enddocs %}

{% docs id_prezzo_carburante %}
Chiave surrogata del prezzo.
{% enddocs %}

{% docs im_altro_costo_esente_eur %}
Altri costi annui non soggetti a IVA, per esempio assicurazione e bollo.
{% enddocs %}

{% docs im_altro_costo_imponibile_eur %}
Altri costi annui soggetti a IVA, senza IVA.
{% enddocs %}

{% docs im_altro_fringe_benefit_eur %}
Altri fringe benefit annui del dipendente, auto esclusa.
{% enddocs %}

{% docs im_canone_eur %}
Canone annuo senza IVA, input dell'utente.
{% enddocs %}

{% docs im_costo_aci_eur_km %}
Costo chilometrico ACI in euro al km. In L1 è quello scritto dall'utente; dal controllo in poi, se manca, è quello del codice ACI.
{% enddocs %}

{% docs im_prezzo_carburante_eur %}
Prezzo del carburante IVA inclusa, input facoltativo. Se è null si usa la media regionale.
{% enddocs %}

{% docs im_prezzo_energia_eur_kwh %}
Prezzo dell'energia elettrica in euro al kWh, IVA inclusa.
{% enddocs %}

{% docs im_prezzo_eur %}
Prezzo comunicato; l'unità è in CD_UNITA_MISURA.
{% enddocs %}

{% docs im_ral_eur %}
Retribuzione annua lorda. Dato personale se riconducibile a una persona.
{% enddocs %}

{% docs im_trattenuta_eur %}
Trattenuta annua al dipendente per l'auto.
{% enddocs %}

{% docs nr_anno_imposta %}
Anno d'imposta.
{% enddocs %}

{% docs nr_autonomia_elettrica_km %}
Autonomia elettrica in km, valore di omologazione.
{% enddocs %}

{% docs nr_cilindrata_cm3 %}
Cilindrata in centimetri cubi.
{% enddocs %}

{% docs nr_consumo_kg100km %}
Consumo di carburante in chili ogni 100 km, per i carburanti venduti al chilo.
{% enddocs %}

{% docs nr_consumo_kwh100km %}
Consumo elettrico in kWh ogni 100 km.
{% enddocs %}

{% docs nr_consumo_l100km %}
Consumo di carburante in litri ogni 100 km.
{% enddocs %}

{% docs nr_emissione_co2_gkm %}
Emissioni di CO2 in g/km, valore di omologazione.
{% enddocs %}

{% docs nr_immatricolazione_n %}
Numero di immatricolazioni della configurazione.
{% enddocs %}

{% docs nr_latitudine %}
Latitudine in gradi, come comunicata.
{% enddocs %}

{% docs nr_longitudine %}
Longitudine in gradi, come comunicata.
{% enddocs %}

{% docs nr_percorrenza_km %}
Chilometri annui totali.
{% enddocs %}

{% docs nr_percorrenza_privata_km %}
Chilometri annui privati, compresi nel totale.
{% enddocs %}

{% docs nr_potenza_kw %}
Potenza in kW.
{% enddocs %}

{% docs nr_riga %}
Numero di riga tecnico.
{% enddocs %}

{% docs pc_contributo_datore_altro %}
Aliquota del datore che si applica anche oltre il massimale INPS.
{% enddocs %}

{% docs pc_contributo_datore_massimale %}
Aliquota del datore che si ferma al massimale INPS.
{% enddocs %}

{% docs pc_contributo_dipendente %}
Aliquota contributiva ordinaria a carico del dipendente.
{% enddocs %}

{% docs ts_caricamento %}
Momento del caricamento.
{% enddocs %}

{% docs ts_comunicazione %}
Momento in cui il gestore ha comunicato il prezzo.
{% enddocs %}

{% docs ek_aci_modello %}
Codice ACI del modello, facoltativo. Vale solo con l'anno: ACI può riassegnare un codice.
{% enddocs %}

{% docs de_modello_aci %}
Marca e modello del codice ACI indicato, per controllare di aver scelto quello giusto. Null senza codice.
{% enddocs %}

{% docs cd_origine_costo_aci %}
UTENTE se il costo ACI è scritto nello scenario, TABELLA se arriva dal codice del modello.
{% enddocs %}

{% docs cd_veicolo %}
Codice del veicolo, creato dal progetto. Guida MIMIT: edizione, pagina e riga del PDF, per esempio 2025-078-08. EEA: `EEA-` e una sigla ricavata dagli attributi.
{% enddocs %}

{% docs de_veicolo %}
Marca e modello del codice veicolo indicato, per controllare di aver scelto quello giusto. Null senza codice.
{% enddocs %}

{% docs cd_origine_consumo %}
UTENTE se almeno un consumo è scritto nello scenario; altrimenti la fonte del codice veicolo: MIMIT o EEA.
{% enddocs %}

{% docs nr_consumo_minimo_l100km %}
Consumo più basso dichiarato per la versione, in litri ogni 100 km. Null se la fonte dà un solo valore.
{% enddocs %}

{% docs nr_consumo_minimo_kwh100km %}
Consumo elettrico più basso dichiarato per la versione, in kWh ogni 100 km. Null se la fonte dà un solo valore.
{% enddocs %}

{% docs nr_emissione_co2_minima_gkm %}
CO2 più bassa dichiarata per la versione, in g/km. Null se la fonte dà un solo valore.
{% enddocs %}
