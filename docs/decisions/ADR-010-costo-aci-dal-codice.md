# ADR-010: il costo ACI si legge dal codice del modello

**Stato:** accettata il 24 dicembre 2026. Sostituisce l'[ADR-006](ADR-006-costo-aci-come-input.md).

**Contesto.** Il costo ACI era un input per due motivi, entrambi superati. ACI pubblica le tabelle con licenza CC BY 4.0, e ogni modello ha un codice: basta che l'utente lo indichi, senza abbinare i nomi.

**Decisione.**
- Le tabelle sono un seed, `RF_COSTO_ACI`, con validità annuale. Sono un parametro fiscale che cambia una volta l'anno, e così la build non dipende dal sito ACI.
- Lo scenario può contenere `EK_ACI_MODELLO`. Il costo si cerca per **codice e anno d'imposta**, perché ACI può riassegnare un codice a un altro modello.
- Un costo scritto dall'utente ha la precedenza. `CD_ORIGINE_COSTO_ACI` dice quale dei due è stato usato.
- Un codice inesistente per quell'anno, o con un'alimentazione diversa da quella dello scenario, manda lo scenario in quarantena.
- `scripts/aggiorna_costi_aci.py` rigenera un anno e si ferma se l'archivio non è come previsto.

**Limiti.**
- Il controllo distingue elettriche, plug-in e altre, non benzina da gasolio. Per questo il risultato mostra marca e modello.
- Tre modelli 2026 non hanno codice, né in Gazzetta né negli Open Data: MG3 1.5 116CV, Alfa Romeo Tonale 1.5 MHEV 175CV e Tonale 1.3 PHEV Q4 270CV. Per loro si scrive il costo a mano.
- Moto e autocaravan sono esclusi.

**Conseguenze.** Il repository cresce di circa 5.000 righe l'anno. Ogni gennaio va caricato l'anno nuovo.
