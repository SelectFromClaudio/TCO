# ADR-009: licenze e dati pubblici senza licenza espressa

**Stato:** accettata il 24 dicembre 2026.

**Contesto.** Finora una fonte senza licenza espressa era esclusa. Per i soggetti pubblici italiani è un criterio troppo stretto: l'[art. 52, c. 2 del CAD](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2005-03-07;82~art52) stabilisce che dati e documenti pubblicati senza una licenza si intendono rilasciati come dati di tipo aperto. Sono quindi riutilizzabili da chiunque, anche a fini commerciali.

**Decisione.** Una fonte è ammessa se ha una delle due basi:

- **A. Licenza espressa** che consente il riuso. Se c'è, prevale sempre, con le sue condizioni.
- **B. Art. 52, c. 2 del CAD**, solo se sono vere tutte queste condizioni:
  1. **Titolare.** Rientra nell'[art. 2, c. 2 del CAD](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2005-03-07;82~art2): pubblica amministrazione, autorità indipendente, gestore di servizi pubblici per quei servizi, società a controllo pubblico non quotata.
  2. **Pubblicazione.** È il titolare a pubblicare i dati, accessibili a tutti: niente credenziali, blocchi aggirati o API interne non documentate.
  3. **Nessuna condizione contraria.** Note legali e pagina dei dati sono state lette e non contengono licenze o limiti al riuso.
  4. **Nessun dato personale.**
  5. **Nessuna esclusione** dell'[art. 3 del D.Lgs. 36/2006](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2006-01-24;36~art3), in particolare diritti di terzi.

Se una condizione non è verificabile, la fonte resta esclusa. Se c'è una clausola generica come "tutti i diritti riservati", la condizione 3 non è soddisfatta e si decide caso per caso.

In ogni caso si citano titolare, URL e data. `docs/sources.md` registra la base, A o B, e per la B l'esito delle condizioni.

**Che cosa non copre.** Soggetti privati e istituzioni europee: per loro serve la base A. Una copia pubblicata da terzi non eredita la base B.

**Effetti sulle fonti già valutate.**

| Fonte | Esito |
|---|---|
| MIMIT, EEA, ARERA | Nessuno: hanno una licenza espressa |
| PUN | Condizione 1 soddisfatta: la piattaforma è del Ministero, con il supporto di GSE e RSE. **Condizione 2 no**: nessun download pubblico né API documentata trovati. Resta esclusa per l'accesso, non più per la licenza |
| Tabelle ACI | Condizione 1 soddisfatta: per statuto l'ACI è un ente pubblico non economico. Restano da verificare le altre sulla versione ufficiale in Gazzetta. Fino ad allora vale l'ADR-006 |
| ISTAT, SITUAS | Titolare pubblico. Note legali da leggere: se indicano una licenza vale la base A |

**Conseguenze.** Più fonti utilizzabili, ma ogni ammissione con la base B richiede cinque controlli scritti. È un'interpretazione del progetto, non un parere legale.
