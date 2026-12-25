// Ready-made queries of the guide on the published database.
import { el, numero, stato, t } from "./app.js";

const MASSIMO = 500;

export async function avvia(banca) {
  const { esegui } = await banca.connetti();
  await esegui("use tco");
  const risposta = await fetch("dati/guida.json");
  if (!risposta.ok) throw new Error(`dati/guida.json: HTTP ${risposta.status}`);
  const guida = (await risposta.json()).filter((voce) => !voce.locale);
  const catalogo = await esegui(`
    select schema_name || '.' || table_name as nome, comment from duckdb_tables()
    where database_name = 'tco'
    order by schema_name != 'l3', nome`);
  const nodo = (id) => document.getElementById(id);
  let ultimo;
  let scelta = guida.find((voce) => voce.id === "prezzi-1") ?? guida[0];

  function tabella(colonne, righe) {
    const numerica = colonne.map((_, i) => righe.some((r) => typeof r[i] === "number"));
    const cella = (valore) => {
      if (valore == null) return "";
      if (typeof valore === "number") return valore.toLocaleString(stato.lingua === "it" ? "it-IT" : "en-GB", { maximumFractionDigits: 6, useGrouping: false });
      return String(valore);
    };
    return el("table", {},
      el("thead", {}, el("tr", {}, colonne.map((c, i) => el("th", { scope: "col", class: numerica[i] && "n" }, c)))),
      el("tbody", {}, righe.map((r) => el("tr", {}, r.map((v, i) => el("td", { class: numerica[i] && "n" }, cella(v)))))),
    );
  }

  function racconta() {
    const esito = nodo("esito");
    esito.className = "";
    if (!ultimo) return void (esito.textContent = "");
    if (ultimo.errore) {
      esito.className = "errore";
      esito.textContent = ultimo.errore;
    } else {
      const chiave = ultimo.righe > MASSIMO ? "query.esito.tagliato" : "query.esito";
      esito.textContent = t(chiave, { righe: numero(ultimo.righe), massimo: MASSIMO, ms: numero(ultimo.ms) });
    }
  }

  async function lancia(voce) {
    const mio = (scelta = voce);
    segna();
    const inizio = performance.now();
    let nuovo, nodi = [];
    try {
      const { colonne, righe } = await esegui(voce.sql);
      nuovo = { righe: righe.length, ms: performance.now() - inizio };
      nodi = [tabella(colonne.map((c) => c.nome), righe.slice(0, MASSIMO))];
    } catch (errore) {
      nuovo = { errore: String(errore.message ?? errore) };
    }
    if (mio !== scelta) return; // another query was chosen meanwhile
    ultimo = nuovo;
    nodo("risultato").replaceChildren(...nodi);
    nodo("risultato").hidden = !nodi.length;
    racconta();
  }

  function segna() {
    nodo("query-titolo").textContent = t(`guida.${scelta.id}`);
    nodo("sql").textContent = scelta.sql;
    for (const pulsante of nodo("pronte").children) pulsante.setAttribute("aria-pressed", String(pulsante.dataset.id === scelta.id));
  }

  function traduci() {
    nodo("pronte").replaceChildren(
      ...guida.map((voce) =>
        el("button", { type: "button", "data-id": voce.id, onclick: () => lancia(voce) }, t(`guida.${voce.id}`)),
      ),
    );
    nodo("tabelle").replaceChildren(tabella([t("query.tabella"), t("query.contenuto")], catalogo.righe));
    segna();
    racconta();
  }

  traduci();
  nodo("banco").hidden = false;
  await lancia(scelta);
  return { traduci };
}
