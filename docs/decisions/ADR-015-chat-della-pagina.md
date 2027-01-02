# ADR-015: chat della pagina

**Stato:** accettata il 25 dicembre 2026. Modifica [ADR-013](ADR-013-pagina-web-pubblica.md): la pagina può contattare un solo altro indirizzo, quello della chat.

**Contesto.** Le query pronte rispondono solo a domande previste. Serve una casella per domande libere, in italiano e in inglese, aperta a tutti, senza superare i 10 € al mese complessivi.

**Decisione.**

```
domanda → API Gateway → Lambda tco-chat → limiti (DynamoDB)
                                        → il modello scrive una query SQL (Bedrock)
                                        → DuckDB la esegue sui dati già pubblici (S3 pagina/)
                                        → il modello commenta il risultato
risposta ← testo, tabella, SQL, data dei prezzi
```

- **Il modello scrive SQL, non numeri.** Un numero che non è nel risultato, nelle regole o nella domanda blocca il testo: resta la tabella. Schema e descrizioni si leggono dai commenti del database, gli esempi dalla guida: nessuna copia da aggiornare.
- **SQL chiuso.** Una sola `SELECT`, database in sola lettura, niente file, rete o estensioni, 5 secondi e 100 righe al massimo. Chi inganna il modello legge solo dati già pubblici.
- **Perimetro nel codice.** Valori residui, canoni, classifiche d'acquisto, noleggiatori e casi personali vengono rifiutati con un codice; la frase la scrive la pagina. Per i casi personali rimanda al calcolatore.
- **Tetto di spesa:** 0,50 $ al giorno e 5 $ al mese. Il costo massimo di una domanda si prenota prima di chiamare il modello e si corregge dopo con quello vero. Se la funzione si interrompe, la prenotazione resta: il conto può essere più alto del vero, mai più basso.
- **Frequenza:** 10 domande all'ora per visitatore, circa 12 al minuto in tutto (un obiettivo, non un tetto rigido: vedi la misura), così restano esecuzioni Lambda libere per il job giornaliero.
- **Traffico anomalo.** Oltre 100 richieste in 5 minuti un allarme CloudWatch manda un'e-mail. Avvisa, non ferma nulla. Il budget da solo arriverebbe con ore di ritardo.
- **Interruttore.** Il workflow `Chat` su GitHub spegne e riaccende l'indirizzo pubblico, anche dallo smartphone. La pagina resta online; merge e `terraform apply` non riaccendono la chat.
- **Riservatezza.** Domande, risposte e indirizzi IP non si salvano né si scrivono nei log. Per il limite per visitatore si tiene un codice HMAC dell'IP, con una chiave casuale che cambia ogni giorno: codice e chiave scadono dopo un giorno, DynamoDB li cancella in genere entro altri due.
- **Il modello è un'impostazione** (`chat_modello` in Terraform). Si prova con `tests/chat/prova_modello.py`, che ha un tetto di spesa obbligatorio.
- **Modello: Qwen3 235B**, venduto da AWS, circa 0,4 centesimi di dollaro a domanda. Su 66 domande mai usate per mettere a punto la chat ne ha risolte 57, l'86%; ha rifiutato tutte quelle da rifiutare. La soglia prevista era il 90%: è stata abbassata all'85% sapendo che **circa una risposta su sette può essere sbagliata**.
- **Rilascio** insieme alla pagina. Senza la variabile `TCO_CHAT` su GitHub, o con `origine: github`, la pagina non ha la chat.

**Alternative scartate.**
- *Claude Haiku 5.5*: AWS ha chiuso senza aumento la richiesta di quota, che è zero.
- *Claude Haiku 4.5*, non provato: chiede un contratto diretto con il produttore e, per stima, costa da 2 a 5 volte tanto, quindi meno domande con lo stesso tetto.
- *Amazon Nova 2 Lite, DeepSeek V3.2, gpt-oss-120b*: provati. Sulle domande nuove la precisione è simile; Nova e gpt-oss sbagliano di più sulle altre, DeepSeek costa il triplo.
- *Modello nel browser*: centinaia di MB da scaricare e risposte peggiori.
- *Archivio di ricerca (RAG)*: la descrizione di tutte le tabelle entra già nella richiesta.
- *Immagine container per la funzione*: la zip basta e non serve un altro archivio di immagini.

**Prova reale (25 dicembre 2026).** 20 domande su AWS: circa 0,45 centesimi di dollaro l'una e 0,4-4,7 secondi di calcolo, fino a 9 di attesa quando più richieste avviano insieme funzioni nuove. Con sei domande nello stesso istante e poco margine, tre sono state fermate e il tetto del giorno non è stato superato.

**Misura del traffico respinto (28 dicembre 2026).** 2.500 richieste non valide, senza chiamare il modello:

| Richieste | Quante | Conteggiate da AWS |
|---|---|---|
| Respinte a chat accesa (429) | 820 | 0 |
| Respinte a chat spenta (404) | 1.657 | 0 |
| Arrivate alla funzione, comprese le domande normali del giorno | 29 | 29 |

L'allarme è scattato 40 secondi dopo la prima richiesta e l'e-mail è arrivata. Il limite di frequenza lascia passare raffiche: 19 richieste in 11 secondi, dal 2 al 4% del totale.

**Conseguenze.**
- Il modello può capire male la domanda pur calcolando bene: tabella e SQL sono sempre visibili, con un avviso.
- Chiunque può esaurire la quota del giorno: la chat si ferma, le query pronte no.
- **Le richieste respinte non si pagano.** In un attacco pesano solo quelle che passano: per stima meno di 1 $ per milione inviato, oltre al tetto del modello. Bastano allarme e interruttore: uno spegnimento automatico permetterebbe a chiunque di spegnere la chat con 100 richieste.
- Le prove con il modello vero costano: si lanciano a mano quando cambiano modello o istruzioni.
- Dopo il 23 giugno 2027 serve il piano AWS a pagamento, o la chat si spegne.
