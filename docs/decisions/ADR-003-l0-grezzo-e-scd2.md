# ADR-003: L0 conserva le righe originali, SCD2 sull'anagrafica

**Stato:** accettata.

**Contesto.** I file MIMIT hanno cambiato separatore nel 2026. In 116 righe su 24.016 il separatore compare anche dentro i nomi di gestori e impianti.

**Decisione.**
1. L0 salva ogni riga com'è, con il separatore rilevato dal file. L'interpretazione avviene in dbt: una correzione non richiede di riscaricare nulla.
2. Una run identica alla precedente non viene riscritta (hash del contenuto).
3. I campi dell'anagrafica si leggono a partire da "Tipo Impianto", non per posizione.
4. L'anagrafica è storicizzata con uno snapshot dbt, datato con la data di estrazione.
5. Il nome del gestore può essere una persona fisica: resta in L0 e non prosegue.

**Conseguenze.**
- Lo snapshot va alimentato in ordine cronologico: ci pensa `scripts/build.sh`.
- Un impianto che sparisce dal file resta corrente. Non incide sui prezzi, che per quell'impianto smettono di arrivare.
- Le modifiche dell'anagrafica tra due estrazioni caricate hanno la data della seconda.
- Regole fiscali: la storia sta nelle colonne di validità dei seed, non in uno snapshot. Conta quando una norma è in vigore, non quando il file è stato modificato.
