# ADR-016: consumi reali accanto a quelli dichiarati

**Stato:** decisa il 26 dicembre 2026, in attesa delle fonti. Nessun dato caricato, nessun calcolo cambiato.

**Contesto.** Il calcolatore usa i consumi di omologazione, di solito più bassi di quelli su strada. Le fonti pubbliche trovate sono due:

- **EEA**, [consumi reali di auto e furgoni](https://www.eea.europa.eu/en/datahub/datahubitem-view/1c1ffad2-34c3-471b-bd69-dd013cdd7b80): valori letti dai computer di bordo, una riga per veicolo, più le medie per costruttore.
- **ISPRA**, [fattori medi del trasporto stradale](https://fetransp.isprambiente.it/): CO₂ e consumo per alimentazione e cilindrata, distinti tra città, extraurbano e autostrada. La nota esplicativa dice che le auto recenti sono tarate sui dati EEA italiani del 2024.

**Decisione.**
- Il consumo reale medio viene da **EEA, per modello**. Se il file non contiene il modello, la scelta si riapre.
- **ISPRA serve solo per il percorso**: rapporto tra ogni percorso e la media della stessa classe, applicato al valore EEA. Il risultato è una stima e la pagina deve dirlo.
- Il calcolo parte dal consumo dichiarato; il visitatore può passare a quello reale.
- Le regole fiscali usano sempre la CO₂ dichiarata.
- Per le plug-in si mostra solo il confronto: benzina reale ed elettricità dichiarata insieme darebbero un costo falso. Per le elettriche resta il dichiarato.
- Nessuna classifica di marche o modelli per scarto.

**Perché non ISPRA da sola.** Le sue medie riguardano le auto in circolazione, la guida del MIMIT le versioni in vendita. Per le diesel tra 1,4 e 2,0 litri ISPRA dà 154 g/km e la guida in media 198: la differenza dipende dalle auto confrontate, non dallo stile di guida.

**Che cosa manca.**
1. **Il file EEA.** Il 26/12/2026 la scheda si apre, il download risponde HTTP 503. La scheda non elenca le colonne: marca e modello sono citati da studi che usano questi dati, letti solo nei risultati di ricerca. Va controllata l'intestazione.
2. **La licenza della banca dati ISPRA.** Il sito principale applica CC BY 4.0 ai propri dati, ma la banca dati è su un altro indirizzo e rimanda a note legali proprie, che chiedono un accesso riservato. Finché non sono leggibili, o ISPRA non conferma, la condizione dell'[ADR-009](ADR-009-licenze-e-open-data-by-default.md) non è soddisfatta e la fonte non si usa: resterebbe la sola media EEA.

**Quando EEA risponde:** leggere l'intestazione, poi catalogo EEA (ADR-004), caricamento con un campione minimo per modello, `MT_CONSUMO_VEICOLO`, pagina e chat.
