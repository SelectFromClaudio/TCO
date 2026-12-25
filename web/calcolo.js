// Runs the dbt models of the TCO on rows typed by the user. No rule is written here:
// the SQL arrives compiled by dbt in dati/calcolo.json.
export async function preparaCalcolo(banca) {
  const risposta = await fetch("dati/calcolo.json");
  if (!risposta.ok) throw new Error(`dati/calcolo.json: HTTP ${risposta.status}`);
  const { colonne, esempio, passi } = await risposta.json();
  const { esegui } = await banca.connetti();
  await esegui("attach if not exists ':memory:' as calcolo");
  for (const schema of ["l0", "l1", "l2", "l3"]) await esegui(`create schema if not exists calcolo.${schema}`);

  const testo = (valore) => `'${String(valore ?? "").replaceAll("'", "''")}'`;

  async function calcola(righe) {
    // Literal dates: current_date needs the ICU extension, which the page does not download.
    const adesso = new Date().toISOString();
    const valori = righe.map(
      (riga) => `(${colonne.map((c) => testo(riga[c])).join(",")}, date '${adesso.slice(0, 10)}', 'UTENTE', 'PAGINA', timestamp '${adesso.slice(0, 19)}')`,
    );
    await esegui(
      `create or replace table calcolo.l0.T_UTENTE_SCENARIO as select * from (values ${valori.join(",")})
       as t (${colonne.join(",")}, DT_ESTRAZIONE, CD_SORGENTE, CD_RUN, TS_CARICAMENTO)`,
    );
    for (const { schema, nome, sql } of passi) {
      await esegui(`create or replace table calcolo.${schema}.${nome} as ${sql}`);
    }
    const leggi = async (sql) => {
      const { colonne: campi, righe: valoriRighe } = await esegui(sql);
      return valoriRighe.map((r) => Object.fromEntries(campi.map((c, i) => [c.nome, r[i]])));
    };
    return {
      risultati: await leggi("select * from calcolo.l3.MT_TCO_SCENARIO order by CD_SCENARIO"),
      scarti: await leggi(
        `select CD_SCENARIO, DE_MOTIVO_SCARTO from calcolo.l2.WK_SCENARIO_CONTROLLO
         where DE_MOTIVO_SCARTO is not null order by CD_SCENARIO`,
      ),
    };
  }

  // One calculation at a time: they share the same tables.
  let coda = Promise.resolve();
  return {
    esempio,
    calcola: (righe) => (coda = coda.catch(() => {}).then(() => calcola(righe))),
  };
}
