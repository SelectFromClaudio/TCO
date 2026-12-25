// DuckDB in the browser: loaded once, from our own site, only when a section needs it.
import * as duckdb from "./lib/duckdb.js";

let pronto;
const ascoltatori = new Set();
const avanzamento = {};
export const ascolta = (funzione) => ascoltatori.add(funzione);

async function scarica(url) {
  const risposta = await fetch(url);
  if (!risposta.ok) throw new Error(`${url}: HTTP ${risposta.status}`);
  avanzamento[url] = { fatti: 0, totale: Number(risposta.headers.get("Content-Length")) || 0 };
  const conta = new TransformStream({
    transform(pezzo, uscita) {
      avanzamento[url].fatti += pezzo.byteLength;
      const somma = (campo) => Object.values(avanzamento).reduce((s, v) => s + v[campo], 0);
      for (const funzione of ascoltatori) funzione(somma("fatti"), somma("totale"));
      uscita.enqueue(pezzo);
    },
  });
  return new Response(risposta.body.pipeThrough(conta).pipeThrough(new DecompressionStream("gzip")));
}

/** Runs SQL and returns { colonne: [{nome, tipo}], righe: [[...]] } with plain values. */
async function esegui(connessione, sql) {
  const tabella = await connessione.query(sql);
  const colonne = tabella.schema.fields.map((campo) => ({ nome: campo.name, tipo: String(campo.type) }));
  const righe = tabella.toArray().map((riga) => {
    const valori = [...riga].map(([, valore]) => valore);
    return valori.map((valore, i) => semplice(valore, colonne[i].tipo));
  });
  return { colonne, righe };
}

function semplice(valore, tipo) {
  if (valore == null) return null;
  if (typeof valore === "bigint") return Number(valore);
  if (tipo.startsWith("Date")) return new Date(Number(valore)).toISOString().slice(0, 10);
  if (tipo.startsWith("Timestamp")) return new Date(Number(valore)).toISOString().slice(0, 19).replace("T", " ");
  if (typeof valore === "object") return String(valore);
  return valore;
}

async function prepara() {
  const [motore, dati, codice] = await Promise.all([
    scarica("lib/duckdb.wasm.gz").then((r) => r.blob()),
    scarica("dati/tco.duckdb.gz").then((r) => r.arrayBuffer()),
    fetch("lib/duckdb-worker.js").then((r) => r.blob()),
  ]);
  // A worker created from a blob inherits the page's security policy: it cannot call other sites.
  const lavoratore = new Worker(URL.createObjectURL(new Blob([codice], { type: "text/javascript" })));
  const db = new duckdb.AsyncDuckDB(new duckdb.VoidLogger(), lavoratore);
  const modulo = URL.createObjectURL(new Blob([motore], { type: "application/wasm" }));
  await db.instantiate(modulo);
  URL.revokeObjectURL(modulo);
  await db.open({ path: ":memory:", query: { castBigIntToDouble: true, castDecimalToDouble: true } });
  await db.registerFileBuffer("tco.duckdb", new Uint8Array(dati));
  const connetti = async () => {
    const connessione = await db.connect();
    return { esegui: (sql) => esegui(connessione, sql) };
  };
  const prima = await connetti();
  await prima.esegui("attach 'tco.duckdb' as tco (read_only)");
  await prima.esegui("set autoinstall_known_extensions = false");
  await prima.esegui("set autoload_known_extensions = false");
  await prima.esegui("set enable_external_access = false");
  return { connetti };
}

export function avvia() {
  pronto ??= prepara().catch((errore) => {
    pronto = undefined;
    throw errore;
  });
  return pronto;
}
