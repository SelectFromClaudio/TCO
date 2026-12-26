# Fonti dei dati

Ultimo controllo: **23 dicembre 2026**; ACI e norme per gli scenari: **24 dicembre 2026**; guida CO₂ ed EEA: **25 dicembre 2026**; consumi reali e fonti alternative: **26 dicembre 2026**.

**Regola** ([ADR-009](decisions/ADR-009-licenze-e-open-data-by-default.md)): una fonte si usa solo con una **licenza espressa** (base A) oppure, per i soggetti pubblici italiani, in base all'**art. 52, c. 2 del CAD** (base B), dopo cinque controlli. Se resta un dubbio, non si usa. I dataset in uso oggi hanno tutti la base A.

## In uso

| Fonte | URL | Formato | Licenza | Aggiornamento |
|---|---|---|---|---|
| MIMIT, prezzi praticati e anagrafica impianti | [pagina del dataset](https://www.mimit.gov.it/it/open-data/elenco-dataset/carburanti-prezzi-praticati-e-anagrafica-degli-impianti) | CSV; separatore `\|` dal 10/02/2026 (il file precedente ne usava un altro: il modulo riconosce anche `;`); prima riga `Estrazione del AAAA-MM-GG` | IODL 2.0, indicata nella pagina | Quotidiano |
| MIMIT, archivio trimestrale | [pagina dell'archivio](https://www.mimit.gov.it/it/open-data/elenco-dataset/carburanti-archivio-prezzi), file su `opendatacarburanti.mise.gov.it` | tar.gz con un CSV al giorno | Stessi dataset, IODL 2.0; la pagina dell'archivio non la ripete | Trimestrale; ultimo caricato: Q3 2026 |
| ACI, costi chilometrici 2026 (`RF_COSTO_ACI`) | [Open Data ACI](https://aci.gov.it/attivita-e-progetti/studi-e-ricerche/open-data/), file `FringeBenefit_2026_Ods.zip` | zip con 16 file ODS | CC BY 4.0, indicata nella pagina e nelle [note legali](https://aci.gov.it/informazioni-per-la-navigazione/note-legali/) | Annuale |
| MIMIT, Guida al risparmio di carburanti e alle emissioni di CO₂, edizione 2025 (`RF_VEICOLO_MIMIT`) | [PDF](https://www.mimit.gov.it/images/stories/normativa/allegati/Guida_CO2_ed_2025.pdf) | PDF, 230 pagine | CC BY 3.0, dalle [note legali](https://www.mimit.gov.it/it/note) del sito; vedi sotto | Annuale |

Attribuzione: *dati MIMIT, Osservatorio prezzi carburanti, IODL 2.0*.

Attribuzione: *Automobile Club d'Italia, Open Data, CC BY 4.0*. Modifiche: solo autovetture con codice, categorie di alimentazione uniformate, date di validità aggiunte.

Attribuzione: *Ministero delle Imprese e del Made in Italy, Guida CO₂ edizione 2025, CC BY 3.0*. Modifiche: tabelle estratte dal PDF, refusi nelle marche corretti, alimentazioni uniformate.

La [pagina web](decisions/ADR-013-pagina-web-pubblica.md) ripete queste attribuzioni nella sezione Informazioni: se cambia una fonte, aggiorna anche `web/testi/`.

**Licenza della guida CO₂:** le note legali del sito mettono «i testi pubblicati» sotto CC BY 3.0, salvo diversa indicazione, e la guida non ne dà una. Interpretazione adottata: vale anche per le tabelle della guida, che è un testo pubblicato dal Ministero.

**Tabelle ACI, controlli del 24/12/2026:**
- Seed e [Gazzetta Ufficiale n. 297 del 23/12/2025, S.O. 40](https://www.gazzettaufficiale.it/eli/gu/2025/12/23/297/so/40/sg/pdf): 4.923 autovetture in entrambi, nessuna differenza di codice, costo o categoria.
- Le note legali vietano di manipolare i contenuti con l'IA alterandone il senso: il futuro bot deve riportare i valori senza modificarli.
- Costi 2027 già in [Gazzetta n. 297 del 22/12/2026, S.O. 46](https://www.gazzettaufficiale.it/eli/gu/2026/12/22/297/so/46/sg/pdf); ACI annuncia i file per il 4 gennaio 2027. Non ancora caricati.

## Norme (seed `RF_*_FRINGE_BENEFIT`)

| Atto | Che cosa stabilisce |
|---|---|
| [D.Lgs. 7 agosto 2026, n. 148, art. 2](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2026;148~art2) | Testo attuale dell'art. 51, c. 4, lett. a) TUIR: 50/20/10%, +50% dopo il quinto anno, +5% per accessori. Riscrive il regime transitorio (L. 207/2024, art. 1, c. 48-bis). Dal periodo d'imposta 2026 |
| [Circolare Agenzia delle Entrate 10/E del 3 luglio 2025](https://www.agenziaentrate.gov.it/portale/documents/20143/8405056/CIRCOLARE_TASSAZIONE_AUTO_USO_PROMISCUO+n.+10+del+3+luglio+2025.pdf/ccaf6f15-2ab8-add4-2283-04a56070acec) | Percentuali previgenti (25/30/50/60% per fascia di CO2) ed esempi. **Superata in parte** dal D.Lgs. 148/2026 |

**Da ricontrollare:**
- Legge di bilancio 2027, non ancora pubblicata in Gazzetta Ufficiale al momento del controllo.
- Passaggio al nuovo testo unico (D.Lgs. 117/2026, art. 53): stesso contenuto, va confermata la data di applicazione per aggiornare la fonte nei seed.
- La circolare 10/E applicava comunque il regime più favorevole ad alcune auto ordinate nel 2024 e consegnate nel primo semestre 2025 (per esempio le elettriche, al 10%). Il nuovo testo non lo dice: il progetto applica la lettera della norma. Interpretazione da confermare.

## Norme per gli scenari di TCO (periodo d'imposta 2026)

| Atto | Che cosa stabilisce | Seed |
|---|---|---|
| [TUIR art. 11](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.del.presidente.della.repubblica:1986-12-22;917~art11) | IRPEF 23/33/43% | `RF_SCAGLIONE_IRPEF` |
| [TUIR art. 13](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.del.presidente.della.repubblica:1986-12-22;917~art13) | Detrazione da lavoro dipendente, rapporti a quattro decimali | `RF_DETRAZIONE_LAVORO` |
| [L. 207/2024, art. 1, c. 4-6](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:legge:2024-12-30;207~art1-com4) | Taglio del cuneo fiscale | `RF_CUNEO_FISCALE` |
| [L. 207/2024, art. 1, c. 390](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:legge:2024-12-30;207~art1-com390) | Soglia di esenzione dei fringe benefit: 1.000 o 2.000 euro, anni 2025-2027 | `RF_SOGLIA_FRINGE_BENEFIT` |
| [Circolare INPS 6/2026](https://www.inps.it/it/it/inps-comunica/atti/circolari-messaggi-e-normativa/dettaglio.circolari-e-messaggi.2026.01.circolare-numero-6-del-30-01-2026_15151.html) | Prima fascia 56.224 euro, massimale 122.295 euro | `RF_SOGLIA_CONTRIBUTIVA` |
| [TUIR art. 164](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.del.presidente.della.repubblica:1986-12-22;917~art164) e [art. 77](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.del.presidente.della.repubblica:1986-12-22;917~art77); [DPR 633/1972, art. 19-bis.1](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.del.presidente.della.repubblica:1972-10-26;633~art19bis.1) e [art. 16](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.del.presidente.della.repubblica:1972-10-26;633~art16) | Deducibilità 70%, IRES 24%, IVA 22% detraibile al 40% | `RF_REGOLA_AUTO_AZIENDA` |

**Interpretazioni adottate:**
- L'auto rientra nella soglia complessiva dei fringe benefit, perché l'art. 51, c. 4 TUIR quantifica i valori "ai fini dell'applicazione del comma 3".
- Il 70% si applica a tutto il costo dell'auto, senza distinguere la quota pari al fringe benefit.
- La trattenuta è trattata come trattenuta in busta paga e concorre per intero al reddito dell'azienda. Se viene fatturata con IVA il risultato cambia.

**Da ricontrollare:**
- Dal 2027 si applicano nuovi testi unici e la legge di bilancio 2027: questi seed scadono il 31/12/2026, salvo la soglia dei fringe benefit.
- Proroga UE della detrazione IVA al 40% (decisione 2025/2529, fino al 31/12/2028): letta solo su fonti secondarie, EUR-Lex non restituiva il testo.

## Verificate, non ancora in uso

| Fonte | Esito |
|---|---|
| [EEA, CO2 auto nuove](https://www.eea.europa.eu/en/datahub/datahubitem-view/fa8b1229-3db6-495d-b18e-9c9b3267c02b) | Licenza CC BY ([note legali](https://www.eea.europa.eu/en/legal-notice)). **Servizio Discodata offline (HTTP 503)**: nessun dato reale caricato. Al suo posto la guida CO₂ del MIMIT. Vedi ADR-004 e ADR-012 |
| [ARERA](https://www.arera.it/termini-e-condizioni-uso-del-sito) | Riuso con CC BY-SA 4.0. La clausola "condividi allo stesso modo" va valutata per i dati derivati. Dataset dei prezzi da individuare |
| [EEA, consumi reali di auto e furgoni](https://www.eea.europa.eu/en/datahub/datahubitem-view/1c1ffad2-34c3-471b-bd69-dd013cdd7b80) | CC BY 4.0, nei metadati del dataset. CSV annuale, ultimo rilascio 3 settembre 2026 con i dati 2024. Controllo del 26/12/2026: scheda raggiungibile, **download offline (HTTP 503)**, colonne non verificate. Vedi [ADR-016](decisions/ADR-016-consumi-reali.md) |
| [ISPRA, fattori medi del trasporto stradale](https://fetransp.isprambiente.it/) | XLSX, aggiornamento annuale, ultimo file 13 novembre 2026. **CC BY 4.0 per interpretazione**, vedi sotto. Controllo del 26/12/2026. Serve solo insieme ai dati EEA, vedi [ADR-016](decisions/ADR-016-consumi-reali.md) |
| [VCA, dati britannici su consumi e CO₂](https://carfueldata.vehicle-certification-agency.gov.uk/downloads/default.aspx) | Alternativa di riserva per i consumi **dichiarati**. CSV, 5.795 versioni, ultimo dato 28 settembre 2026. Il [catalogo governativo](https://www.data.gov.uk/dataset/07766da5-6bd8-4024-ace5-44b20e5fa85c/car-fuel-data-co2-and-vehicle-tax-tools) indica Creative Commons Attribution, senza versione. **Riuso consentito con attribuzione, con una riserva**, vedi sotto |

**Licenza della banca dati ISPRA:** interpretazione adottata il 26/12/2026, non una conferma dell'ente.
- Le [note legali](https://www.isprambiente.gov.it/it/note-legali) di ISPRA mettono i dati del sito sotto CC BY 4.0, salvo diversa indicazione, e richiamano l'art. 11 della L. 132/2016.
- L'[art. 11](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:legge:2016-06-28;132~art11) garantisce a tutti i cittadini la divulgazione libera della rete del sistema informativo ambientale (SINA), gestito da ISPRA.
- La banca dati è su un altro indirizzo, ma riporta il logo e il contatto SINA, ed è elencata nel [sito principale](https://www.isprambiente.gov.it/it/banche-dati/banche-dati-folder/aria/emissioni-in-atmosfera). Il file si scarica senza accesso.
- **Riserva:** le note legali specifiche della banca dati chiedono credenziali e non sono state lette. Se indicassero limiti, la fonte va tolta.

Attribuzione da usare: *ISPRA, Banca dati dei fattori di emissione medi del trasporto stradale in Italia, CC BY 4.0*, con l'indirizzo della pagina.

**Dati britannici VCA:** controllo del 26/12/2026.
- **A favore:** valori WLTP, potenza in CV e cilindrata per versione. Dei 20 modelli recenti usati per provare ADEME ne manca uno. Dove marca, nome, alimentazione e cilindrata coincidono (415 righe della guida MIMIT), la CO₂ massima rientra nell'intervallo britannico, con 3 g/km di tolleranza, in 320 casi.
- **Limiti:** nessun consumo reale. Le versioni sono quelle vendute nel Regno Unito: solo 784 righe della guida su 2.347 trovano lo stesso nome di modello, e mancano 11 marche, tra cui BYD, Lancia e Land Rover. La Panda ibrida non c'è, la Grande Panda sì.
- **Abbinamento con ACI:** una sola versione possibile per il 25% delle righe, più di una per il 27%, nessuna per il 48%. È una prova automatica, non controllata riga per riga: tra gli abbinamenti unici c'è almeno un errore.
- **Licenza:** riuso consentito citando la fonte, con una riserva.
  - La pagina dei dati riporta «© Crown copyright». Per gli [Archivi nazionali](https://www.nationalarchives.gov.uk/information-management/re-using-public-sector-information/uk-government-licensing-framework/crown-copyright/) la licenza predefinita per la maggior parte di questi dati è la [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/), compatibile con CC BY 4.0.
  - Il catalogo governativo indica invece Creative Commons Attribution: le due licenze sono diverse, ma entrambe permettono il riuso con attribuzione.
  - **Riserva:** la regola vale per «la maggior parte» dei dati, e le [avvertenze VCA](https://www.vehicle-certification-agency.gov.uk/fuel-consumption-co2/car-fuel-data-co2-and-vehicle-tax-tools-disclaimer) non sono leggibili dall'ambiente di lavoro (HTTP 403). Vanno lette prima di usare i dati.

## Escluse

| Fonte | Motivo |
|---|---|
| [ICCT, European Vehicle Market Statistics 2026/27](https://theicct.org/publication/european-vehicle-market-statistics-pocketbook-2026/) | [CC BY-SA 4.0](https://theicct.org/legal), ma solo statistiche aggregate: nessun modello di auto. L'autore scrive che non vanno considerate dati ufficiali |
| [Guida CO₂, edizione 2023](https://www.mit.gov.it/nfsmitgov/files/media/pubblicazioni/2023-11/Guida_CO2_2023.pdf) (sito MIT) | [CC BY 3.0](https://www.mit.gov.it/note-legali). È la stessa guida già in uso, in un'edizione superata: il progetto usa la 2025 |
| [ADEME, Car Labelling](https://www.data.gouv.fr/datasets/ademe-car-labelling) (Francia) | Licence Ouverte. File aggiornato a dicembre 2026, ma modelli vecchi: su 20 modelli recenti della guida MIMIT ne mancano 17. Mancano anche 19 marche |
| [EPA e DOE, fueleconomy.gov](https://www.fueleconomy.gov/feg/download.shtml) (Stati Uniti) | Auto del mercato americano e stime dell'etichetta EPA, non valori di omologazione europei (WLTP): consumi e CO₂ non si confrontano con quelli italiani né servono per le regole fiscali. File e licenza non verificati: il 26/12/2026 il sito era in manutenzione |
| JRC-IDEES | CC BY 4.0, ma solo totali e medie per Paese: nessun modello di auto |
| Piattaforma Unica Nazionale (PUN) | Base B possibile, ma **manca l'accesso**: nessun download pubblico né API documentata trovati. Il [decreto 16 marzo 2023](https://www.gazzettaufficiale.it/eli/id/2023/05/22/23A02948/sg) (allegato 1) prevede il costo in euro/kWh e l'estrazione in formati aperti, con livelli di accesso diversi per tipo di utente. Il prezzo della ricarica pubblica resta un input |

## Dati compilati nel progetto

- `RF_PROVINCIA`: provincia → regione, compilata a mano. Coincide con le 110 province di [SITUAS](https://situas.istat.it/) (ISTAT, report 64) al 24/12/2026, comprese le nuove province sarde. `scripts/confronto_province.py` ripete il confronto con l'API documentata da SITUAS; i dati ISTAT sono solo confrontati, non salvati. Il MIMIT usa ancora le sigle precedenti al 2026: il suo `SU` è Sud Sardegna, quello ISTAT è Sulcis Iglesiente. Per la regione non cambia nulla.
- `RF_CARBURANTE`: classificazione delle 59 descrizioni commerciali e intervalli di prezzo plausibili. Sono scelte di progetto, non dati della fonte.
