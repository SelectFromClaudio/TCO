# Fonti dei dati

Ultimo controllo: **23 dicembre 2026**; norme per gli scenari: **24 dicembre 2026**. Regola: se la licenza non è chiara, la fonte non si usa.

## In uso

| Fonte | URL | Formato | Licenza | Aggiornamento |
|---|---|---|---|---|
| MIMIT, prezzi praticati e anagrafica impianti | [pagina del dataset](https://www.mimit.gov.it/it/open-data/elenco-dataset/carburanti-prezzi-praticati-e-anagrafica-degli-impianti) | CSV; separatore `\|` dal 10/02/2026 (il file precedente ne usava un altro: il modulo riconosce anche `;`); prima riga `Estrazione del AAAA-MM-GG` | IODL 2.0, indicata nella pagina | Quotidiano |
| MIMIT, archivio trimestrale | [pagina dell'archivio](https://www.mimit.gov.it/it/open-data/elenco-dataset/carburanti-archivio-prezzi), file su `opendatacarburanti.mise.gov.it` | tar.gz con un CSV al giorno | Stessi dataset, IODL 2.0; la pagina dell'archivio non la ripete | Trimestrale; ultimo caricato: Q3 2026 |

Attribuzione: *dati MIMIT, Osservatorio prezzi carburanti, IODL 2.0*.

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
| [EEA, CO2 auto nuove](https://www.eea.europa.eu/en/datahub/datahubitem-view/fa8b1229-3db6-495d-b18e-9c9b3267c02b) | Licenza CC BY ([note legali](https://www.eea.europa.eu/en/legal-notice)). **Servizio Discodata offline (HTTP 503)**: nessun dato reale caricato. Vedi ADR-004 |
| [ARERA](https://www.arera.it/termini-e-condizioni-uso-del-sito) | Riuso con CC BY-SA 4.0. La clausola "condividi allo stesso modo" va valutata per i dati derivati. Dataset dei prezzi da individuare |

## Escluse

| Fonte | Motivo |
|---|---|
| Piattaforma Unica Nazionale (PUN) | Licenza non trovata. Il prezzo della ricarica pubblica resta un input |
| Tabelle ACI dei costi chilometrici | Pubblicate in Gazzetta Ufficiale, ma licenza di riuso non trovata. Il costo ACI resta un input (ADR-006) |

## Dati compilati nel progetto

- `RF_PROVINCIA`: provincia → regione, compilata a mano. Il sito ISTAT non era raggiungibile: **confronto con l'elenco ufficiale da fare**.
- `RF_CARBURANTE`: classificazione delle 59 descrizioni commerciali e intervalli di prezzo plausibili. Sono scelte di progetto, non dati della fonte.
